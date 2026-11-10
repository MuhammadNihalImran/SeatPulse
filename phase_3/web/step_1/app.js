// Step 1: Video stream auto-reconnect if interrupted
const img = document.getElementById("video-stream");
img.onerror = () => {
    setTimeout(() => {
        img.src = "/video?t=" + new Date().getTime();
    }, 1000);
};

