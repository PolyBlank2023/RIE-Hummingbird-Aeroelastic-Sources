"""Execute only an immutable V2 reader with the explicit missing-codec alias."""
import runpy,sys
import encoding_compat
import mesh_export_recovery as recovery

def main():
    recovery.verify_ready()
    if len(sys.argv)<2 or sys.argv[1] not in ('register_refined_serial.py','prepare_refined16_routes.py'):raise ValueError('Explicit supported V2 reader required')
    source=recovery.V2/sys.argv[1];sys.argv=[str(source),*sys.argv[2:]]
    encoding_compat.install();runpy.run_path(str(source),run_name='__main__')
if __name__=='__main__':main()
