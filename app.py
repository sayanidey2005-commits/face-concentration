from flask import Flask, render_template, Response, jsonify, request
import cv2
import numpy as np
import mediapipe as mp
import time
import threading
from datetime import datetime

app = Flask(__name__)

# Initialize MediaPipe Face Mesh
mp_face_mesh = mp.solutions.face_mesh
mp_drawing = mp.solutions.drawing_utils
mp_drawing_styles = mp.solutions.drawing_styles

class ConcentrationDetector:
    def __init__(self):
        self.face_mesh = mp_face_mesh.FaceMesh(
            static_image_mode=False,
            max_num_faces=1,
            refine_landmarks=True,
            min_detection_confidence=0.7,
            min_tracking_confidence=0.5
        )
        self.concentration_score = 0
        self.focus_frames = 0
        self.distraction_count = 0
        self.session_data = []
        self.last_update = time.time()
        
        # Eye landmarks indices for MediaPipe
        self.LEFT_EYE_INDICES = [33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246]
        self.RIGHT_EYE_INDICES = [362, 382, 381, 380, 374, 373, 390, 249, 263, 466, 388, 387, 386, 385, 384, 398]
        self.MOUTH_INDICES = [78, 95, 88, 178, 87, 14, 317, 402, 318, 324, 308, 415, 310, 311, 312, 13]

    def calculate_eye_aspect_ratio(self, landmarks, eye_indices):
        """Calculate Eye Aspect Ratio for blink detection"""
        try:
            points = [landmarks[i] for i in eye_indices]
            
            # Vertical distances
            A = np.linalg.norm(np.array(points[1]) - np.array(points[7]))
            B = np.linalg.norm(np.array(points[2]) - np.array(points[6]))
            C = np.linalg.norm(np.array(points[3]) - np.array(points[5]))
            
            # Horizontal distance
            D = np.linalg.norm(np.array(points[0]) - np.array(points[4]))
            
            ear = (A + B + C) / (3.0 * D)
            return ear
        except:
            return 0.3

    def calculate_mouth_aspect_ratio(self, landmarks, mouth_indices):
        """Calculate Mouth Aspect Ratio for mouth opening detection"""
        try:
            points = [landmarks[i] for i in mouth_indices]
            
            # Vertical distances
            A = np.linalg.norm(np.array(points[2]) - np.array(points[10]))
            B = np.linalg.norm(np.array(points[4]) - np.array(points[8]))
            
            # Horizontal distance
            C = np.linalg.norm(np.array(points[0]) - np.array(points[6]))
            
            mar = (A + B) / (2.0 * C)
            return mar
        except:
            return 0.5

    def analyze_concentration(self, landmarks):
        """Analyze facial features to determine concentration level"""
        try:
            left_ear = self.calculate_eye_aspect_ratio(landmarks, self.LEFT_EYE_INDICES[:8])
            right_ear = self.calculate_eye_aspect_ratio(landmarks, self.RIGHT_EYE_INDICES[:8])
            avg_ear = (left_ear + right_ear) / 2.0
            
            mar = self.calculate_mouth_aspect_ratio(landmarks, self.MOUTH_INDICES[:12])
            
            # Concentration scoring logic
            score = 50  # Base score
            
            # Eye aspect ratio contribution
            if 0.2 <= avg_ear <= 0.4:  # Normal eye openness
                score += 20
            elif avg_ear < 0.2:  # Possibly blinking or squinting
                score -= 10
            else:  # Eyes too wide open
                score -= 5
            
            # Mouth aspect ratio contribution
            if mar < 0.7:  # Mouth closed
                score += 15
            else:  # Mouth open
                score -= 10
            
            # Head pose estimation (simplified)
            nose_tip = landmarks[1]
            left_eye = landmarks[33]
            right_eye = landmarks[263]
            
            eye_distance = np.linalg.norm(np.array(left_eye) - np.array(right_eye))
            if abs(nose_tip[0] - (left_eye[0] + right_eye[0])/2) < eye_distance * 0.3:
                score += 15  # Head facing forward
            
            # Apply temporal smoothing
            current_time = time.time()
            time_diff = current_time - self.last_update
            
            if score > 60:
                self.focus_frames = min(self.focus_frames + 1, 30)
            else:
                self.focus_frames = max(self.focus_frames - 1, 0)
            
            # Final score with momentum
            final_score = max(0, min(100, score))
            final_score = (final_score * 0.7) + (self.focus_frames / 30.0 * 100 * 0.3)
            
            self.last_update = current_time
            self.concentration_score = final_score
            
            # Track distractions
            if final_score < 40:
                self.distraction_count += 1
            
            return {
                'concentration_score': int(final_score),
                'eye_aspect_ratio': round(avg_ear, 3),
                'mouth_aspect_ratio': round(mar, 3),
                'status': 'Focused' if final_score > 70 else 
                         'Moderate' if final_score > 50 else 
                         'Distracted',
                'timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            return {
                'concentration_score': 0,
                'status': 'Error',
                'error': str(e)
            }

# Global detector instance
detector = ConcentrationDetector()

def generate_frames():
    camera = cv2.VideoCapture(0)
    camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    camera.set(cv2.CAP_PROP_FPS, 30)
    
    while True:
        success, frame = camera.read()
        if not success:
            break
        
        # Flip frame horizontally for mirror effect
        frame = cv2.flip(frame, 1)
        
        # Convert BGR to RGB
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        
        # Process frame with MediaPipe
        results = detector.face_mesh.process(rgb_frame)
        
        concentration_data = {
            'concentration_score': 0,
            'status': 'No face detected',
            'eye_aspect_ratio': 0,
            'mouth_aspect_ratio': 0
        }
        
        if results.multi_face_landmarks:
            for face_landmarks in results.multi_face_landmarks:
                # Extract landmarks
                landmarks = []
                h, w, _ = frame.shape
                for landmark in face_landmarks.landmark:
                    x = int(landmark.x * w)
                    y = int(landmark.y * h)
                    landmarks.append((x, y))
                
                # Analyze concentration
                concentration_data = detector.analyze_concentration(landmarks)
                
                # Draw face mesh
                mp_drawing.draw_landmarks(
                    image=frame,
                    landmark_list=face_landmarks,
                    connections=mp_face_mesh.FACEMESH_TESSELATION,
                    landmark_drawing_spec=None,
                    connection_drawing_spec=mp_drawing_styles.get_default_face_mesh_tesselation_style()
                )
                
                # Display concentration information
                color = (0, 255, 0) if concentration_data['status'] == 'Focused' else (0, 255, 255) if concentration_data['status'] == 'Moderate' else (0, 0, 255)
                
                cv2.putText(frame, f"Concentration: {concentration_data['concentration_score']}%", 
                           (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
                cv2.putText(frame, f"Status: {concentration_data['status']}", 
                           (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
                cv2.putText(frame, f"Eye AR: {concentration_data['eye_aspect_ratio']}", 
                           (10, 90), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
                cv2.putText(frame, f"Mouth AR: {concentration_data['mouth_aspect_ratio']}", 
                           (10, 110), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
        
        # Encode frame
        ret, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
        frame_bytes = buffer.tobytes()
        
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')

@app.route('/')
def home():
    return render_template('home.html')

@app.route('/detection')
def detection():
    return render_template('detection.html')

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/contact')
def contact():
    return render_template('contact.html')

@app.route('/video_feed')
def video_feed():
    return Response(generate_frames(), 
                   mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/api/concentration_data')
def concentration_data():
    return jsonify({
        'score': detector.concentration_score,
        'status': 'Focused' if detector.concentration_score > 70 else 
                 'Moderate' if detector.concentration_score > 50 else 
                 'Distracted',
        'distraction_count': detector.distraction_count,
        'session_duration': len(detector.session_data)
    })

@app.route('/api/reset_session', methods=['POST'])
def reset_session():
    detector.session_data = []
    detector.distraction_count = 0
    detector.concentration_score = 0
    detector.focus_frames = 0
    return jsonify({'status': 'success'})


@app.route('/api/camera_status')
def camera_status():
    """Check if camera is available"""
    try:
        camera = cv2.VideoCapture(0)
        if camera.isOpened():
            success, frame = camera.read()
            camera.release()
            return jsonify({'available': success, 'status': 'Camera is working'})
        else:
            return jsonify({'available': False, 'status': 'Camera not accessible'})
    except Exception as e:
        return jsonify({'available': False, 'status': f'Error: {str(e)}'})

# Add error handling to video feed
def generate_frames():
    camera = None
    try:
        camera = cv2.VideoCapture(0)
        if not camera.isOpened():
            raise Exception("Could not open camera")
        
        camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        camera.set(cv2.CAP_PROP_FPS, 30)
        
        while True:
            success, frame = camera.read()
            if not success:
                break
            
            # Flip frame horizontally for mirror effect
            frame = cv2.flip(frame, 1)
            
            # Convert BGR to RGB
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            
            # Process frame with MediaPipe
            results = detector.face_mesh.process(rgb_frame)
            
            concentration_data = {
                'concentration_score': 0,
                'status': 'No face detected',
                'eye_aspect_ratio': 0,
                'mouth_aspect_ratio': 0
            }
            
            if results.multi_face_landmarks:
                for face_landmarks in results.multi_face_landmarks:
                    # Extract landmarks
                    landmarks = []
                    h, w, _ = frame.shape
                    for landmark in face_landmarks.landmark:
                        x = int(landmark.x * w)
                        y = int(landmark.y * h)
                        landmarks.append((x, y))
                    
                    # Analyze concentration
                    concentration_data = detector.analyze_concentration(landmarks)
                    
                    # Draw face mesh
                    mp_drawing.draw_landmarks(
                        image=frame,
                        landmark_list=face_landmarks,
                        connections=mp_face_mesh.FACEMESH_TESSELATION,
                        landmark_drawing_spec=None,
                        connection_drawing_spec=mp_drawing_styles.get_default_face_mesh_tesselation_style()
                    )
                    
                    # Display concentration information
                    color = (0, 255, 0) if concentration_data['status'] == 'Focused' else (0, 255, 255) if concentration_data['status'] == 'Moderate' else (0, 0, 255)
                    
                    cv2.putText(frame, f"Concentration: {concentration_data['concentration_score']}%", 
                               (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
                    cv2.putText(frame, f"Status: {concentration_data['status']}", 
                               (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
            
            # Encode frame
            ret, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
            frame_bytes = buffer.tobytes()
            
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
    
    except Exception as e:
        print(f"Camera error: {e}")
        # Generate error frame
        error_frame = np.zeros((480, 640, 3), dtype=np.uint8)
        cv2.putText(error_frame, "Camera Error", (200, 240), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
        cv2.putText(error_frame, "Please check camera permissions", (150, 280), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        
        ret, buffer = cv2.imencode('.jpg', error_frame)
        frame_bytes = buffer.tobytes()
        
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
    
    finally:
        if camera:
            camera.release()

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)