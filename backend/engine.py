import base64

import cv2
import numpy as np


class ProctorEngine:
    def __init__(self):
        self.face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')

        self.no_face_buffer = 0
        self.multiple_faces_buffer = 0

        self.no_face_threshold = 8
        self.multiple_faces_threshold = 6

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

            faces = self.face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=4, minSize=(50, 50))
            face_count = len(faces)

            self.no_face_buffer = self.no_face_buffer + 1 if face_count == 0 else 0
            self.multiple_faces_buffer = self.multiple_faces_buffer + 1 if face_count > 1 else 0

            active_infractions = []
            if self.multiple_faces_buffer >= self.multiple_faces_threshold:
                active_infractions.append('multiple_faces')
            if self.no_face_buffer >= self.no_face_threshold:
                active_infractions.append('no_face')

            return {
                'face_count': face_count,
                'active_infractions': active_infractions,
                'is_infraction': bool(active_infractions),
            }
        except Exception as exc:
            return {'error': f'Frame processing error: {exc}'}
