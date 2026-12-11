/* SOURCE-ONLY capture candidate. Not Fluent-compiled or executed.
   No grid motion, force, hb_position, table, or node-update flags are touched.
   Run ONLY in a fresh working directory with actual wing_zone_membership.csv:
   side,thread_id (0=left,1=right). Include every intended wall AND shadow zone.
   A zone assignment still requires actual geometry/mesh review. */
#include "udf.h"
#include <stdio.h>
#define HB_CAPTURE_MAX_ZONES 64
DEFINE_ON_DEMAND(hb_capture_baffle_membership_candidate_v1) {
#if !RP_HOST
    Domain *d;Thread *tf,*shadow;Node *node;face_t face;
    FILE *in,*nodes,*done,*existing;char line[256];int side[HB_CAPTURE_MAX_ZONES],id[HB_CAPTURE_MAX_ZONES];
    int count=0,s,z,k,n,tid,shadow_id;long long faces,occurrences;
#if RP_NODE
    if(!ONE_COMPUTE_NODE_P){Error("HB capture: exactly one compute node required.\n");return;}
#endif
    existing=fopen("baffle_capture_nodes.csv","r");if(existing){fclose(existing);Error("HB capture: preserve existing node capture; use a fresh directory.\n");return;}
    existing=fopen("baffle_capture_complete.csv","r");if(existing){fclose(existing);Error("HB capture: preserve existing completion receipt.\n");return;}
    in=fopen("wing_zone_membership.csv","r");if(!in){Error("HB capture: actual explicit wing-zone assignment required.\n");return;}
    while(fgets(line,sizeof(line),in)) {
        if(sscanf(line,"%d,%d",&s,&tid)!=2)continue;
        if(s<0||s>1||tid<=0||count>=HB_CAPTURE_MAX_ZONES){fclose(in);Error("HB capture: invalid/capacity zone assignment.\n");return;}
        for(k=0;k<count;k++)if(id[k]==tid){fclose(in);Error("HB capture: duplicate zone assignment.\n");return;}
        side[count]=s;id[count++]=tid;
    }
    fclose(in);if(count<2){Error("HB capture: both wings required.\n");return;}
    d=Get_Domain(1);nodes=fopen("baffle_capture_nodes.csv","w");done=fopen("baffle_capture_complete.csv","w");
    if(!nodes||!done){if(nodes)fclose(nodes);if(done)fclose(done);Error("HB capture: output unavailable.\n");return;}
    fprintf(nodes,"side,thread_id,shadow_thread_id,face_id,node_id,x_m,y_m,z_m\n");
    fprintf(done,"side,thread_id,shadow_thread_id,face_count,node_occurrences,complete\n");
    for(z=0;z<count;z++) {
        tf=Lookup_Thread(d,id[z]);if(!tf||THREAD_TYPE(tf)!=THREAD_F_WALL){fclose(nodes);fclose(done);Error("HB capture: actual assigned wall zone unavailable; incomplete capture rejected.\n");return;}
        shadow=THREAD_SHADOW(tf);shadow_id=shadow?THREAD_ID(shadow):-1;faces=occurrences=0;
        begin_f_loop(face,tf) {
            faces++;
            f_node_loop(face,tf,n) {
                node=F_NODE(face,tf,n);occurrences++;
                fprintf(nodes,"%d,%d,%d,%lld,%lld,%.17g,%.17g,%.17g\n",side[z],id[z],shadow_id,(long long)face,(long long)NODE_ID(node),(double)NODE_X(node),(double)NODE_Y(node),(double)NODE_Z(node));
            }
        } end_f_loop(face,tf)
        fprintf(done,"%d,%d,%d,%lld,%lld,1\n",side[z],id[z],shadow_id,faces,occurrences);
    }
    fclose(nodes);fclose(done);
    Message("HB_CAPTURE_CANDIDATE_COMPLETE zones=%d serial_only=1 no_motion=1 no_flow=1\n",count);
#endif
}
