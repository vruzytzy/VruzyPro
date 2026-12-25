import os
import threading

def start(data_dir):
    os.environ['VRUZY_ANDROID'] = '1'
    os.environ['VRUZY_DATA_DIR'] = data_dir

    import VruzyPro

    thread = threading.Thread(
        target=VruzyPro.main,
        daemon=True
    )
    thread.start()
