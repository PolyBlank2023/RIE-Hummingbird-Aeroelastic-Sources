#include "udf.h"
#include <stdio.h>
#include <stdlib.h>
#include <math.h>

/* Current elastic-rate12cycle source-owned Fluent26.1 packet; NOT compiled for this input yet. Exactly one compute node is admitted.
   Absolute SI WORLD positions, with no extra CG transform or phase wrapping.
   Requires explicitly verified wing_threads.csv and node_bindings.csv before
   mesh movement. No aerodynamic loads, forces or flow state are prescribed. */

#if !RP_HOST
#include "recorded_surface_table.h"
#define HB_MAX_BINDINGS 200000
typedef struct { int side,i,j; long long id; double u,v,offset; } HBBinding;
static HBBinding hb_bindings[HB_MAX_BINDINGS];
static int hb_count=0,hb_loaded=0,hb_threads_loaded=0;
static int hb_thread_ids[2]={-1,-1};

static int hb_single_node(void) {
#if RP_NODE
    if(!ONE_COMPUTE_NODE_P) {
        Error("HB: this version requires exactly one compute node; parallel node remapping is unqualified.\n");
        return 0;
    }
#endif
    return 1;
}

static int hb_compare(const void *aa,const void *bb) {
    const HBBinding *a=(const HBBinding *)aa,*b=(const HBBinding *)bb;
    if(a->side!=b->side)return a->side<b->side?-1:1;
    return a->id<b->id?-1:(a->id>b->id?1:0);
}

static int hb_load_threads(void) {
    char line[512];FILE *f;int s,id,count=0;
    if(hb_threads_loaded)return 1;
    f=fopen("wing_threads.csv","r");
    if(!f){Error("HB: verified wing_threads.csv is required before wall capture or movement.\n");return 0;}
    while(fgets(line,sizeof(line),f))if(sscanf(line,"%d,%d",&s,&id)==2) {
        if(s<0||s>1||id<=0||hb_thread_ids[s]!=-1){fclose(f);Error("HB: invalid or duplicate wall thread registration.\n");return 0;}
        hb_thread_ids[s]=id;count++;
    }
    fclose(f);
    if(count!=2||hb_thread_ids[0]==hb_thread_ids[1]){Error("HB: independent left/right wall thread IDs are required.\n");return 0;}
    hb_threads_loaded=1;return 1;
}

static int hb_load_bindings(void) {
    char line[512];FILE *f;int k,sides[2]={0,0};
    if(hb_loaded)return 1;
    f=fopen("node_bindings.csv","r");
    if(!f){Error("HB: accepted node_bindings.csv is required before mesh movement.\n");return 0;}
    while(fgets(line,sizeof(line),f)) {
        HBBinding b;
        if(sscanf(line,"%d,%lld,%d,%d,%lf,%lf,%lf",&b.side,&b.id,&b.i,&b.j,&b.u,&b.v,&b.offset)!=7)continue;
        if(b.side<0||b.side>1||b.id<0||b.i<0||b.i>=HB_NS-1||b.j<0||b.j>=HB_NC-1||b.u<0||b.u>1||b.v<0||b.v>1||!isfinite(b.u)||!isfinite(b.v)||!isfinite(b.offset)) {
            fclose(f);Error("HB: invalid node registration indices/weights.\n");return 0;
        }
        if(hb_count>=HB_MAX_BINDINGS){fclose(f);Error("HB: binding capacity exceeded.\n");return 0;}
        hb_bindings[hb_count++]=b;sides[b.side]++;
    }
    fclose(f);
    if(!sides[0]||!sides[1]){Error("HB: both wing node registrations are required.\n");return 0;}
    qsort(hb_bindings,hb_count,sizeof(HBBinding),hb_compare);
    for(k=1;k<hb_count;k++)if(hb_compare(&hb_bindings[k-1],&hb_bindings[k])==0){Error("HB: duplicate side/node registration.\n");return 0;}
    hb_loaded=1;return 1;
}

static int hb_position(int side,const HBBinding *b,double t,double out[3]) {
    int k=0,a,p;double q,delta,c[4][3],ds[3],dc[3],normal[3],norm;
    const int di[4]={0,1,0,1},dj[4]={0,0,1,1};
    const double w[4]={(1-b->u)*(1-b->v),b->u*(1-b->v),(1-b->u)*b->v,b->u*b->v};
    if(!isfinite(t)||t<hb_times[0]-1e-12||t>hb_times[HB_NT-1]+1e-12){Error("HB: time outside recorded horizon; no wrap or extrapolation.\n");return 0;}
    if(t<hb_times[0])t=hb_times[0];if(t>hb_times[HB_NT-1])t=hb_times[HB_NT-1];
    while(k<HB_NT-2&&hb_times[k+1]<=t)k++;
    delta=hb_times[k+1]-hb_times[k];q=(t-hb_times[k])/delta;
    for(a=0;a<3;a++) {
        out[a]=0;
        for(p=0;p<4;p++) {
            c[p][a]=(1-q)*hb_positions[k][side][b->i+di[p]][b->j+dj[p]][a]+q*hb_positions[k+1][side][b->i+di[p]][b->j+dj[p]][a];
            out[a]+=w[p]*c[p][a];
        }
        ds[a]=(1-b->v)*(c[1][a]-c[0][a])+b->v*(c[3][a]-c[2][a]);
        dc[a]=(1-b->u)*(c[2][a]-c[0][a])+b->u*(c[3][a]-c[1][a]);
    }
    normal[0]=ds[1]*dc[2]-ds[2]*dc[1];normal[1]=ds[2]*dc[0]-ds[0]*dc[2];normal[2]=ds[0]*dc[1]-ds[1]*dc[0];
    norm=sqrt(normal[0]*normal[0]+normal[1]*normal[1]+normal[2]*normal[2]);
    if(norm<=1e-16){Error("HB: degenerate recorded surface patch.\n");return 0;}
    for(a=0;a<3;a++)out[a]+=b->offset*normal[a]/norm;
    return 1;
}

static void hb_apply(Dynamic_Thread *dt,int side,double time) {
    Thread *tf;face_t face;Node *node;int n;double x[3];HBBinding key,*binding;
    if(!hb_single_node()||!hb_load_threads()||!hb_load_bindings())return;
    tf=DT_THREAD(dt);
    if(THREAD_ID(tf)!=hb_thread_ids[side]){Error("HB: grid-motion hook does not match explicit wing thread registration.\n");return;}
    SET_DEFORMING_THREAD_FLAG(THREAD_T0(tf));
    begin_f_loop(face,tf) {
        f_node_loop(face,tf,n) {
            node=F_NODE(face,tf,n);if(!NODE_POS_NEED_UPDATE(node))continue;
            key.side=side;key.id=(long long)NODE_ID(node);
            binding=(HBBinding *)bsearch(&key,hb_bindings,hb_count,sizeof(HBBinding),hb_compare);
            if(!binding){Error("HB: unregistered wall node; remeshing/new node IDs are not admitted.\n");return;}
            if(!hb_position(side,binding,time,x))return;
            NODE_POS_UPDATED(node);NODE_X(node)=x[0];NODE_Y(node)=x[1];NODE_Z(node)=x[2];
        }
    } end_f_loop(face,tf)
}
#endif

DEFINE_GRID_MOTION(hb_elastic12_left_v1,domain,dt,time,dtime) {
#if !RP_HOST
    hb_apply(dt,0,time);
#endif
}
DEFINE_GRID_MOTION(hb_elastic12_right_v1,domain,dt,time,dtime) {
#if !RP_HOST
    hb_apply(dt,1,time);
#endif
}

/* No mesh/flow access: compile-loaded Fluent arithmetic probe is independently
   checked against the actual raw recordings by verify_current_replay.py. */
DEFINE_ON_DEMAND(hb_elastic12_probe_v1) {
#if !RP_HOST
    FILE *f;int k,s,p,q,samples=0;double t,x[3];HBBinding b;
    const int is[5]={0,0,10,19,19},js[5]={0,7,4,0,7};
    const double us[5]={0,.3,.5,.7,1},vs[5]={0,.7,.5,.3,1},offsets[5]={0,.0005,0,-.0005,0};
    if(!hb_single_node())return;
    f=fopen("udf_interpolation_probe.csv","w");
    if(!f){Error("HB: cannot create interpolation probe.\n");return;}
    fprintf(f,"interval,side,span_cell,chord_cell,u,v,normal_offset_m,time_s,x_m,y_m,z_m\n");
    for(k=0;k<HB_NT-1;k++)for(q=0;q<2+(k==HB_NT-2);q++) {
        t=q==0?hb_times[k]:(q==1?.5*(hb_times[k]+hb_times[k+1]):hb_times[k+1]);
        for(s=0;s<2;s++)for(p=0;p<5;p++) {
            b.side=s;b.i=is[p];b.j=js[p];b.u=us[p];b.v=vs[p];b.offset=offsets[p];
            if(!hb_position(s,&b,t,x)){fclose(f);return;}
            fprintf(f,"%d,%d,%d,%d,%.17g,%.17g,%.17g,%.17g,%.17g,%.17g,%.17g\n",k,s,b.i,b.j,b.u,b.v,b.offset,t,x[0],x[1],x[2]);samples++;
        }
    }
    fclose(f);Message("HB_ELASTIC12_PROBE_COMPLETE samples=%d one_compute_node=1 no_mesh_motion=1 no_flow=1\n",samples);
#endif
}

DEFINE_ON_DEMAND(hb_dump_registration_nodes_v1) {
#if !RP_HOST
    Domain *d;Thread *tf;face_t face;Node *node;int s,n;FILE *f;
    if(!hb_single_node()||!hb_load_threads())return;
    d=Get_Domain(1);f=fopen("registration_nodes.csv","w");
    if(!f){Error("HB: cannot create node capture.\n");return;}
    fprintf(f,"side,node_id,x_m,y_m,z_m\n");
    for(s=0;s<2;s++) {
        tf=Lookup_Thread(d,hb_thread_ids[s]);
        if(!tf){fclose(f);Error("HB: explicitly registered wall thread unavailable.\n");return;}
        begin_f_loop(face,tf){f_node_loop(face,tf,n){node=F_NODE(face,tf,n);fprintf(f,"%d,%lld,%.17g,%.17g,%.17g\n",s,(long long)NODE_ID(node),(double)NODE_X(node),(double)NODE_Y(node),(double)NODE_Z(node));}}end_f_loop(face,tf)
    }
    fclose(f);
#endif
}
