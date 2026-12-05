How the control room and robot communicate with each other

FFmpegVideo
    Uses FFmpeg to process and stream video feed
    Handles video streaming

SimpleSocket
    Simplification of the Socket library
    Sends bits back and forth
    Has no compression for large amounts of bits (example, lidar or video feed), so we should use better stuff when we can