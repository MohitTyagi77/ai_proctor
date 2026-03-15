import cv2
import numpy as np
import base64


class ProctorEngine:
    def __init__(self):
        self.face_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        )
        self.eye_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + 'haarcascade_eye.xml'
        )

        # Stabilization windows to avoid noisy alerts.
        self.no_face_buffer = 0
        self.multiple_faces_buffer = 0
        self.eyes_closed_buffer = 0

        self.no_face_threshold = 8
        self.multiple_faces_threshold = 6
        self.eyes_closed_threshold = 7

    def _decode_frame(self, base64_image):
        if ',' in base64_image:
            base64_image = base64_image.split(',', 1)[1]

        image_bytes = base64.b64decode(base64_image)
        np_arr = np.frombuffer(image_bytes, np.uint8)
        return cv2.imdecode(np_arr, cv2.IMREAD_COLOR)

    def process_frame(self, base64_image):
        try:
            image = self._decode_frame(base64_image)
            if image is None:
                return {'error': 'Failed to decode image'}

            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            gray = cv2.equalizeHist(gray)

            faces = self.face_cascade.detectMultiScale(
                gray,
                scaleFactor=1.1,
                minNeighbors=4,
                minSize=(50, 50),
            )

            face_count = len(faces)
            eyes_detected = 0
            eyes_closed_suspected = False

            # Reset + update individual buffers.
            if face_count == 0:
                self.no_face_buffer += 1
            else:
                self.no_face_buffer = 0

            if face_count > 1:
                self.multiple_faces_buffer += 1
            else:
                self.multiple_faces_buffer = 0

            if face_count == 1:
                x, y, w, h = faces[0]
                # Focus on upper region where eyes should appear.
                roi_gray = gray[y:y + int(h * 0.65), x:x + w]
                detected_eyes = self.eye_cascade.detectMultiScale(
                    roi_gray,
                    scaleFactor=1.1,
                    minNeighbors=5,
                    minSize=(18, 18),
                )
                eyes_detected = len(detected_eyes)
                eyes_closed_suspected = eyes_detected == 0

                if eyes_closed_suspected:
                    self.eyes_closed_buffer += 1
                else:
                    self.eyes_closed_buffer = 0
            else:
                self.eyes_closed_buffer = 0

            active_infractions = []
            if self.multiple_faces_buffer >= self.multiple_faces_threshold:
                active_infractions.append('multiple_faces')
            if self.no_face_buffer >= self.no_face_threshold:
                active_infractions.append('no_face')
            if self.eyes_closed_buffer >= self.eyes_closed_threshold:
                active_infractions.append('eyes_closed')

            return {
                'face_count': face_count,
                'eyes_detected': eyes_detected,
                'eyes_closed_suspected': eyes_closed_suspected,
                'active_infractions': active_infractions,
                'is_infraction': bool(active_infractions),
                'infraction_type': active_infractions[0] if active_infractions else None,
            }

        except Exception as e:
            print(f"Error in process_frame: {e}")
            return {'error': str(e)}
