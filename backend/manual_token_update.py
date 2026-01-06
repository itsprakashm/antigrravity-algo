from app import app
from token_manager import download_and_update_instruments
from instrument_master_resolver import InstrumentMasterResolver

def run_update():
    try:
        with app.app_context():
            print("Starting manual token update...")
            # create_all ensure tables exist
            from models import db
            db.create_all()
            
            success, msg = download_and_update_instruments(app)
            if success:
                print(f"Success: {msg}")
                # Also verify if we can resolve futures now
                resolver = InstrumentMasterResolver(app)
                nf_fut = resolver.get_futures_token('NIFTY')
                bn_fut = resolver.get_futures_token('BANKNIFTY')
                print(f"Verification - NIFTY FUT: {nf_fut}")
                print(f"Verification - BANKNIFTY FUT: {bn_fut}")
            else:
                print(f"Failed: {msg}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    run_update()
