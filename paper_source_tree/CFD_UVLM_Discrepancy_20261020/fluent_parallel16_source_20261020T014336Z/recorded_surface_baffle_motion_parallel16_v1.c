/* INDEPENDENT SIXTEEN-RANK SOURCE CANDIDATE, not compiled or MPI-qualified.
 * hb_position and recorded_surface_table include remain byte-for-byte unchanged.
 * Actual fresh rank-local captures + complete serial-boundary coverage required.
 * No global NODE_ID assumption, repartitioning, remeshing, new IDs, force or wrap. */
#include "udf.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#if !RP_HOST
#include "recorded_surface_table.h"
#ifndef HB_MAX_BINDINGS
#define HB_MAX_BINDINGS 200000
#endif
#ifndef HB_MAX_MEMBERS
#define HB_MAX_MEMBERS 400000
#endif
#define HB_MAX_ZONES 64
typedef struct { int side,i,j; long long id; double u,v,offset,x0[3]; } HBBinding;
typedef struct { int side,id,shadow,begin,end,initialized; long long faces,occurrences; } HBZone;
typedef struct { int side,thread,seen; long long id; } HBMember;
static HBBinding hb_bindings[HB_MAX_BINDINGS];
static HBMember hb_members[HB_MAX_MEMBERS];
static HBZone hb_zones[HB_MAX_ZONES];
static int hb_count=0,hb_member_count=0,hb_zone_count=0,hb_loaded=0,hb_invalid=0;
static int hb_fail(const char *message) { hb_invalid=1;Error("HB baffle: %s\n",message);return 0; }
static int hb_sixteen(void) {
#if RP_NODE
    if(compute_node_count!=16||myid<0||myid>=16)return hb_fail("exactly sixteen freshly captured compute ranks required");
#else
    return hb_fail("parallel16 candidate requires a compute-node build, never serial");
#endif
    return !hb_invalid;
}
static FILE *hb_rank_file(const char *stem) {
    char path[256];
#if RP_NODE
    if(snprintf(path,sizeof(path),"%s_rank_%d.csv",stem,myid)<0)return NULL;
#else
    return NULL;
#endif
    return fopen(path,"r");
}
static int hb_header(FILE *f,const char *expected) {
    char line[512];if(!fgets(line,sizeof(line),f))return 0;
    line[strcspn(line,"\r\n")]=0;return strcmp(line,expected)==0;
}
static int hb_compare(const void *aa,const void *bb) {
    const HBBinding *a=(const HBBinding *)aa,*b=(const HBBinding *)bb;
    if(a->side!=b->side)return a->side<b->side?-1:1;
    return a->id<b->id?-1:(a->id>b->id?1:0);
}
static int hb_member_compare(const void *aa,const void *bb) {
    const HBMember *a=(const HBMember *)aa,*b=(const HBMember *)bb;
    if(a->thread!=b->thread)return a->thread<b->thread?-1:1;
    return a->id<b->id?-1:(a->id>b->id?1:0);
}
static HBZone *hb_zone(int id) {int k;for(k=0;k<hb_zone_count;k++)if(hb_zones[k].id==id)return &hb_zones[k];return NULL;}
static HBBinding *hb_binding(int side,long long id) {
    HBBinding key;key.side=side;key.id=id;
    return (HBBinding *)bsearch(&key,hb_bindings,hb_count,sizeof(HBBinding),hb_compare);
}
static HBMember *hb_member(int thread,long long id) {
    HBMember key;key.thread=thread;key.id=id;
    return (HBMember *)bsearch(&key,hb_members,hb_member_count,sizeof(HBMember),hb_member_compare);
}
static int hb_load(void) {
    FILE *f;char line[512],tail;int k,sides[2]={0,0};static unsigned char used[HB_MAX_BINDINGS];int rank,count,ready;
    if(hb_invalid)return 0;if(hb_loaded)return 1;
    memset(used,0,sizeof(used));
    f=hb_rank_file("parallel16_ready");
    if(!f)return hb_fail("actual global coverage preparation marker required for this rank");
    if(!hb_header(f,"rank,compute_nodes,source_ready")||!fgets(line,sizeof(line),f)||sscanf(line,"%d,%d,%d %c",&rank,&count,&ready,&tail)!=3){fclose(f);return hb_fail("bad rank preparation marker");}
#if RP_NODE
    if(rank!=myid||count!=16||ready!=1){fclose(f);return hb_fail("wrong rank/global coverage marker");}
#endif
    if(fgets(line,sizeof(line),f)){fclose(f);return hb_fail("extra preparation marker rows");}fclose(f);
    f=hb_rank_file("wing_threads_parallel16");
    if(!f)return hb_fail("actual capture-derived thread allowlist required");
    if(!hb_header(f,"side,thread_id,shadow_thread_id,local_face_count,local_node_occurrences")){fclose(f);return hb_fail("bad thread header");}
    while(fgets(line,sizeof(line),f)) {
        HBZone z;
        if(sscanf(line,"%d,%d,%d,%lld,%lld %c",&z.side,&z.id,&z.shadow,&z.faces,&z.occurrences,&tail)!=5||z.side<0||z.side>1||z.faces<0||z.occurrences<0||((z.faces==0)!=(z.occurrences==0))||z.id<=0||(z.shadow!=-1&&z.shadow<=0)||hb_zone(z.id)||hb_zone_count>=HB_MAX_ZONES){fclose(f);return hb_fail("invalid/duplicate thread route");}
        z.begin=z.end=-1;z.initialized=0;hb_zones[hb_zone_count++]=z;sides[z.side]++;
    }
    fclose(f);if(!sides[0]||!sides[1])return hb_fail("both wing thread sets required");
    for(k=0;k<hb_zone_count;k++)if(hb_zones[k].shadow!=-1) {
        HBZone *other=hb_zone(hb_zones[k].shadow);
        if(!other||other->side!=hb_zones[k].side||other->id==hb_zones[k].id||other->shadow!=hb_zones[k].id)return hb_fail("nonreciprocal/cross-wing shadow route");
    }
    f=hb_rank_file("node_bindings_parallel16");if(!f)return hb_fail("actual node bindings required");
    if(!hb_header(f,"side,node_id,span_cell,chord_cell,span_weight,chord_weight,normal_offset_m,x0_m,y0_m,z0_m")){fclose(f);return hb_fail("bad binding header");}
    while(fgets(line,sizeof(line),f)) {
        HBBinding b;
        if(sscanf(line,"%d,%lld,%d,%d,%lf,%lf,%lf,%lf,%lf,%lf %c",&b.side,&b.id,&b.i,&b.j,&b.u,&b.v,&b.offset,&b.x0[0],&b.x0[1],&b.x0[2],&tail)!=10||b.side<0||b.side>1||b.id<0||b.i<0||b.i>=HB_NS-1||b.j<0||b.j>=HB_NC-1||!isfinite(b.u)||!isfinite(b.v)||!isfinite(b.offset)||!isfinite(b.x0[0])||!isfinite(b.x0[1])||!isfinite(b.x0[2])||b.u<0||b.u>1||b.v<0||b.v>1||fabs(b.offset)>1e-10||hb_count>=HB_MAX_BINDINGS){fclose(f);return hb_fail("invalid binding/finite weight/zero-offset guard");}
        hb_bindings[hb_count++]=b;
    }
    fclose(f);qsort(hb_bindings,hb_count,sizeof(HBBinding),hb_compare);
    for(k=0;k<hb_count;k++) {
        if(k&&hb_compare(&hb_bindings[k-1],&hb_bindings[k])==0)return hb_fail("duplicate side/node binding");
        if(hb_bindings[k].side==0&&hb_binding(1,hb_bindings[k].id))return hb_fail("node ID aliases left/right; unqualified identity scope");
    }
    f=hb_rank_file("node_thread_membership_parallel16");if(!f)return hb_fail("actual per-thread membership required");
    if(!hb_header(f,"side,thread_id,node_id")){fclose(f);return hb_fail("bad membership header");}
    while(fgets(line,sizeof(line),f)) {
        HBMember m;HBZone *z;HBBinding *b;
        if(sscanf(line,"%d,%d,%lld %c",&m.side,&m.thread,&m.id,&tail)!=3||m.id<0||hb_member_count>=HB_MAX_MEMBERS){fclose(f);return hb_fail("invalid membership");}
        z=hb_zone(m.thread);b=hb_binding(m.side,m.id);
        if(!z||z->side!=m.side||!b){fclose(f);return hb_fail("membership/wing/binding mismatch");}
        used[b-hb_bindings]=1;m.seen=0;hb_members[hb_member_count++]=m;
    }
    fclose(f);qsort(hb_members,hb_member_count,sizeof(HBMember),hb_member_compare);
    for(k=0;k<hb_member_count;k++) {
        HBZone *z=hb_zone(hb_members[k].thread);
        if(k&&hb_member_compare(&hb_members[k-1],&hb_members[k])==0)return hb_fail("duplicate thread/node membership");
        if(z->begin<0)z->begin=k;z->end=k+1;
    }
    for(k=0;k<hb_zone_count;k++)if((hb_zones[k].begin<0)!=(hb_zones[k].faces==0))return hb_fail("empty-local route/membership inconsistency");
    for(k=0;k<hb_count;k++)if(!used[k])return hb_fail("binding absent from all actual thread memberships");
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

static void hb_apply_candidate(Dynamic_Thread *dt,int side,double time) {
    Thread *tf,*shadow;HBZone *z;face_t face;Node *node;HBMember *member;HBBinding *binding;
    int n,k,a,unique=0,moved=0,skipped=0;long long faces=0,occurrences=0;double x[3],e0,et;
    if(!hb_sixteen()||!hb_load())return;
    if(!isfinite(time)||time<hb_times[0]-1e-12||time>hb_times[HB_NT-1]+1e-12){hb_fail("callback time outside unchanged recorded horizon");return;}
    tf=DT_THREAD(dt);z=hb_zone(THREAD_ID(tf));
    if(!z||z->side!=side||THREAD_TYPE(tf)!=THREAD_F_WALL){hb_fail("callback wing/thread is not on actual allowlist");return;}
    shadow=THREAD_SHADOW(tf);
    if((shadow?THREAD_ID(shadow):-1)!=z->shadow){hb_fail("actual wall/shadow relation differs from captured route");return;}
    for(k=z->begin;k<z->end;k++)hb_members[k].seen=0;
    /* Validate EVERY actual node/membership and time before ANY position write,
       including shared nodes whose Fluent update flag is already clear. */
    begin_f_loop(face,tf) {
        faces++;
        f_node_loop(face,tf,n) {
            occurrences++;
            node=F_NODE(face,tf,n);member=hb_member(z->id,(long long)NODE_ID(node));
            binding=hb_binding(side,(long long)NODE_ID(node));
            if(!member||!binding){hb_fail("new/unregistered actual node; remeshing not admitted");return;}
            if(!member->seen){member->seen=1;unique++;}
            if(!hb_position(side,binding,time,x)){hb_fail("recorded-position preflight failed");return;}
            if(!z->initialized) {
                e0=et=0;
                for(a=0;a<3;a++) {
                    double p=a==0?NODE_X(node):(a==1?NODE_Y(node):NODE_Z(node));
                    if(!isfinite(p)){hb_fail("nonfinite actual initial coordinate");return;}
                    if(fabs(p-binding->x0[a])>e0)e0=fabs(p-binding->x0[a]);
                    if(fabs(p-x[a])>et)et=fabs(p-x[a]);
                }
                if(e0>1e-12&&et>1e-12){hb_fail("first callback identity/coordinate differs from captured T0 or current exact target");return;}
            }
        }
    } end_f_loop(face,tf)
    if(unique!=z->end-z->begin||faces!=z->faces||occurrences!=z->occurrences){hb_fail("actual local callback coverage differs from captured partition");return;}
    z->initialized=1;
    if(!faces) {
#if RP_NODE
        Message("HB_PARALLEL16_CALLBACK rank=%d compute_nodes=%d side=%d thread=%d time=%.17g unique=0 faces=0 occurrences=0 empty_local=1 runtime_qualified=0\n",myid,compute_node_count,side,z->id,time);
#endif
        return;
    }
    SET_DEFORMING_THREAD_FLAG(THREAD_T0(tf));
    begin_f_loop(face,tf) {
        f_node_loop(face,tf,n) {
            node=F_NODE(face,tf,n);if(!NODE_POS_NEED_UPDATE(node)){skipped++;continue;}
            binding=hb_binding(side,(long long)NODE_ID(node));
            if(!hb_position(side,binding,time,x))return;
            NODE_POS_UPDATED(node);NODE_X(node)=x[0];NODE_Y(node)=x[1];NODE_Z(node)=x[2];moved++;
        }
    } end_f_loop(face,tf)
    #if RP_NODE
    Message("HB_PARALLEL16_CALLBACK rank=%d compute_nodes=%d side=%d thread=%d time=%.17g unique=%d faces=%lld occurrences=%lld moved_occurrences=%d skipped_occurrences=%d empty_local=0 runtime_qualified=0\n",myid,compute_node_count,side,z->id,time,unique,faces,occurrences,moved,skipped);
#endif
}

#endif
DEFINE_GRID_MOTION(hb_baffle_left_parallel16_v1,domain,dt,time,dtime) {
#if !RP_HOST
    hb_apply_candidate(dt,0,time);
#endif
}
DEFINE_GRID_MOTION(hb_baffle_right_parallel16_v1,domain,dt,time,dtime) {
#if !RP_HOST
    hb_apply_candidate(dt,1,time);
#endif
}
