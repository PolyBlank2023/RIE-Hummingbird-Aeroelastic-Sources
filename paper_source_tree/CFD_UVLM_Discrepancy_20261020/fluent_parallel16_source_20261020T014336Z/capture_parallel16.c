/* Sixteen-rank capture SOURCE CANDIDATE; no runtime partition qualification.
 * Rank-local NODE_ID/face_t values are never asserted to be global identities.
 * No principal-face filter, geometry update or node update flag is used.
 * Actual wing_zone_membership.csv: side,thread_id (0=left,1=right), including
 * both actual wall/shadow zones for each wing. Null local threads fail: an
 * absent thread is NOT evidence of an empty local face set.
 */
#include "udf.h"
#include <stdio.h>
#define HB_CAPTURE_MAX_ZONES 64

DEFINE_ON_DEMAND(hb_capture_baffle_membership_parallel16_v1) {
#if RP_NODE
    Domain *d;Thread *tf,*shadow;Node *node;face_t face;
    FILE *in,*nodes,*done,*existing;
    char line[256],nodes_name[128],complete_name[128];
    int side[HB_CAPTURE_MAX_ZONES],id[HB_CAPTURE_MAX_ZONES];
    int count=0,s,z,k,n,tid,shadow_id,sides[2]={0,0};
    long long faces,occurrences;
    if(compute_node_count!=16||myid<0||myid>=16) {
        Error("HB parallel16 capture: exactly sixteen compute ranks0..15 required.\n");return;
    }
    sprintf(nodes_name,"baffle_capture_nodes_rank_%d.csv",myid);
    sprintf(complete_name,"baffle_capture_complete_rank_%d.csv",myid);
    existing=fopen(nodes_name,"r");
    if(existing){fclose(existing);Error("HB parallel16 capture: preserve existing rank node capture.\n");return;}
    existing=fopen(complete_name,"r");
    if(existing){fclose(existing);Error("HB parallel16 capture: preserve existing rank completion.\n");return;}
    in=fopen("wing_zone_membership.csv","r");
    if(!in){Error("HB parallel16 capture: actual explicit wing-zone assignment required.\n");return;}
    while(fgets(line,sizeof(line),in)) {
        if(sscanf(line,"%d,%d",&s,&tid)!=2)continue;
        if(s<0||s>1||tid<=0||count>=HB_CAPTURE_MAX_ZONES) {
            fclose(in);Error("HB parallel16 capture: invalid/capacity zone assignment.\n");return;
        }
        for(k=0;k<count;k++)if(id[k]==tid) {
            fclose(in);Error("HB parallel16 capture: duplicate zone assignment.\n");return;
        }
        side[count]=s;id[count++]=tid;sides[s]++;
    }
    fclose(in);
    if(count!=4||sides[0]!=2||sides[1]!=2) {
        Error("HB parallel16 capture: actual wall and shadow for both wings required.\n");return;
    }
    d=Get_Domain(1);
    /* Validate each actual local thread even when it has zero local faces. */
    for(z=0;z<count;z++) {
        tf=Lookup_Thread(d,id[z]);
        if(!tf||THREAD_TYPE(tf)!=THREAD_F_WALL) {
            Error("HB parallel16 capture: local assigned wall thread unavailable; no empty proof invented.\n");return;
        }
    }
    nodes=fopen(nodes_name,"w");done=fopen(complete_name,"w");
    if(!nodes||!done) {
        if(nodes)fclose(nodes);if(done)fclose(done);
        Error("HB parallel16 capture: rank output unavailable.\n");return;
    }
    fprintf(nodes,"rank,compute_nodes,side,thread_id,shadow_thread_id,face_id,node_ordinal,node_id,x_m,y_m,z_m\n");
    fprintf(done,"rank,compute_nodes,side,thread_id,shadow_thread_id,face_count,node_occurrences,complete\n");
    for(z=0;z<count;z++) {
        tf=Lookup_Thread(d,id[z]);
        shadow=THREAD_SHADOW(tf);shadow_id=shadow?THREAD_ID(shadow):-1;
        faces=occurrences=0;
        begin_f_loop(face,tf) {
            faces++;
            f_node_loop(face,tf,n) {
                node=F_NODE(face,tf,n);occurrences++;
                fprintf(nodes,"%d,%d,%d,%d,%d,%lld,%d,%lld,%.17g,%.17g,%.17g\n",
                    myid,compute_node_count,side[z],id[z],shadow_id,(long long)face,n,
                    (long long)NODE_ID(node),(double)NODE_X(node),(double)NODE_Y(node),(double)NODE_Z(node));
            }
        } end_f_loop(face,tf)
        /* Zero local faces/occurrences is explicit, with a real local wall tf. */
        fprintf(done,"%d,%d,%d,%d,%d,%lld,%lld,1\n",myid,compute_node_count,
            side[z],id[z],shadow_id,faces,occurrences);
    }
    if(ferror(nodes)||ferror(done)) {
        fclose(nodes);fclose(done);Error("HB parallel16 capture: rank output write failed.\n");return;
    }
    fclose(nodes);fclose(done);
    Message("HB_CAPTURE_PARALLEL16_COMPLETE rank=%d compute_nodes=%d zones=%d local_ids_only=1 no_motion=1 no_flow=1\n",
        myid,compute_node_count,count);
#else
#if !RP_HOST
    Error("HB parallel16 capture: use matching sixteen-rank parallel NODE library.\n");
#endif
#endif
}
