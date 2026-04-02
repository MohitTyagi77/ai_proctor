const socket = io();
const video = document.getElementById('videoElement');
const canvas = document.getElementById('videoCanvas');
const ctx = canvas.getContext('2d');
const trustScoreValue = document.getElementById('trustScoreValue');
const circle = document.querySelector('.progress-ring__circle');
const alertOverlay = document.getElementById('alertOverlay');
const alertMessage = document.getElementById('alertMessage');
const alertList = document.getElementById('alertList');
const logContainer = document.getElementById('logContainer');
const statusText = document.getElementById('statusText');
const faceCountText = document.getElementById('faceCount');
const connectionStatus = document.getElementById('connectionStatus');
const toggleLogBtn = document.getElementById('toggleLogBtn');
const sidebar = document.getElementById('sidebar');
const sessionIdText = document.getElementById('sessionIdText');
const downloadReportBtn = document.getElementById('downloadReportBtn');
const initState = document.getElementById('initState');

let activeSessionId = null;
let isFrameLoopActive = false;

const radius = circle.r.baseVal.value;
const circumference = radius * 2 * Math.PI;

circle.style.strokeDasharray = `${circumference} ${circumference}`;
circle.style.strokeDashoffset = 0;

const infractionText = {
    multiple_faces: 'Multiple faces detected',
    no_face: 'Candidate not visible',
};

function setProgress(percent) {
    const offset = circumference - (percent / 100) * circumference;
    circle.style.strokeDashoffset = offset;
    trustScoreValue.textContent = `${percent}%`;

    if (percent < 50) {
        circle.style.stroke = 'var(--danger-color)';
    } else if (percent < 80) {
        circle.style.stroke = 'var(--warning-color)';
    } else {
        circle.style.stroke = 'var(--success-color)';
    }
}

function updateAlertList(events = []) {
    alertList.innerHTML = '';

    if (!events.length) {
        const li = document.createElement('li');
        li.className = 'muted';
        li.textContent = 'No active alerts';
        alertList.append(li);
        return;
    }

    events.forEach((event) => {
        const li = document.createElement('li');
        const label = infractionText[event.type] || event.type;
        const when = new Date(event.timestamp).toLocaleTimeString();
        li.textContent = `${label} (${when})`;
        alertList.append(li);
    });
}

function addLog(message, isViolation, timestamp = new Date()) {
    const div = document.createElement('div');
    div.className = `log-entry ${isViolation ? 'violation' : ''}`;
    const time = new Date(timestamp).toLocaleTimeString();
    div.textContent = `[${time}] ${message}`;
    logContainer.prepend(div);

    if (logContainer.children.length > 30) {
        logContainer.removeChild(logContainer.lastChild);
    }
}

function setInitializationState(text, type = 'warn') {
    initState.textContent = text;
    initState.className = `chip chip-${type}`;
}

function startFrameLoop() {
    if (isFrameLoopActive) return;
    isFrameLoopActive = true;

    const sendFrame = () => {
        if (!isFrameLoopActive) return;

        if (video.readyState === video.HAVE_ENOUGH_DATA) {
            canvas.width = video.videoWidth;
            canvas.height = video.videoHeight;
            ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
            socket.emit('video_frame', { image: canvas.toDataURL('image/jpeg', 0.55) });
        }

        setTimeout(sendFrame, 400);
    };

    sendFrame();
}

async function initializeVideo() {
    try {
        const stream = await navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 480 } });
        video.srcObject = stream;
        setInitializationState('Camera ready', 'ok');
        startFrameLoop();
    } catch (err) {
        statusText.textContent = 'No Face Detected';
        setInitializationState('Camera unavailable', 'error');
        addLog('Camera unavailable. Enable camera permission and refresh.', true);
    }
}

initializeVideo();

socket.on('connect', () => {
    connectionStatus.textContent = 'Live';
    connectionStatus.style.background = 'var(--success-color)';
});

socket.on('session_started', (payload) => {
    activeSessionId = payload.session_id;
    sessionIdText.textContent = `Session: ${activeSessionId}`;
    addLog(`Session ${activeSessionId} started`, false);
});

socket.on('disconnect', () => {
    connectionStatus.textContent = 'Disconnected';
    connectionStatus.style.background = 'var(--danger-color)';
    statusText.textContent = 'No Face Detected';
});

socket.on('processing_error', (payload) => {
    addLog(payload.message || 'Frame processing error', true);
});

socket.on('proctor_result', (data) => {
    setProgress(data.trust_score);

    if (data.session_id && !activeSessionId) {
        activeSessionId = data.session_id;
        sessionIdText.textContent = `Session: ${activeSessionId}`;
    }

    faceCountText.textContent = `Faces: ${data.face_count}`;
    statusText.textContent = data.status || 'Monitoring Active';

    const events = data.infraction_events || [];
    updateAlertList(events);

    if (events.length) {
        const msg = infractionText[events[0].type] || 'Infraction detected';
        alertOverlay.style.opacity = 1;
        alertMessage.textContent = msg;
        statusText.style.color = 'var(--danger-color)';
        addLog(msg, true, data.timestamp);
    } else {
        alertOverlay.style.opacity = 0;
        statusText.style.color = 'var(--text-primary)';
    }
});

downloadReportBtn.addEventListener('click', () => {
    if (!activeSessionId) {
        addLog('Session not ready yet for report export', false);
        return;
    }

    window.open(`/api/session/${activeSessionId}/report?format=csv`, '_blank');
    addLog(`Exported report for session ${activeSessionId}`, false);
});

toggleLogBtn.addEventListener('click', () => {
    sidebar.classList.toggle('sidebar-open');
});
