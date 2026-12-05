import cv2
import numpy as np
import time
import subprocess
import threading
import Subsystem_Libraries.Coms.FFmpegVideo as FFmpegVideo

listener = FFmpegVideo.FFmpegReceiver(
    ip="0.0.0.0",
    port=5000,
    height=480,
    width=640,
    start=True
)

try:
    while True:
        frame = listener.get_frame()
        if frame is not None:
            cv2.imshow("Live Video", frame)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
except KeyboardInterrupt:
    print("Stopping the listener...")
finally:
    listener.stop_stream()
    cv2.destroyAllWindows()