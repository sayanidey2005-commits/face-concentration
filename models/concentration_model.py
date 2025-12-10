import numpy as np
import cv2
import mediapipe as mp
from sklearn.ensemble import RandomForestClassifier
import joblib
import os
from datetime import datetime
import json

class AdvancedConcentrationModel:
    def __init__(self):
        self.face_mesh = mp.solutions.face_mesh.FaceMesh(
            static_image_mode=False,
            max_num_faces=1,
            refine_landmarks=True,
            min_detection_confidence=0.7,
            min_tracking_confidence=0.5
        )
        
        # Initialize metrics
        self.eye_ar_threshold = 0.25
        self.mouth_ar_threshold = 0.7
        self.concentration_score = 0
        self.focus_frames = 0
        self.distraction_count = 0
        self.session_data = []
        
        # Load or initialize ML model
        self.ml_model = self.initialize_ml_model()
        
    def initialize_ml_model(self):
        """Initialize or load the machine learning model"""
        model_path = 'models/concentration_rf_model.pkl'
        if os.path.exists(model_path):
            return joblib.load(model_path)
        else:
            # Create a simple Random Forest classifier
            model = RandomForestClassifier(n_estimators=100, random_state=42)
            # In a real scenario, you would train this model with your data
            return model
    
    def calculate_eye_aspect_ratio(self, landmarks, eye_indices):
        """Calculate Eye Aspect Ratio for blink detection"""
        try:
            # Get the required landmarks
            points = [landmarks[i] for i in eye_indices]
            
            # Calculate vertical distances
            vertical1 = np.linalg.norm(np.array(points[1]) - np.array(points[5]))
            vertical2 = np.linalg.norm(np.array(points[2]) - np.array(points[4]))
            
            # Calculate horizontal distance
            horizontal = np.linalg.norm(np.array(points[0]) - np.array(points[3]))
            
            # Eye Aspect Ratio
            ear = (vertical1 + vertical2) / (2.0 * horizontal)
            return ear
            
        except Exception as e:
            print(f"Error calculating EAR: {e}")
            return 0.0
    
    def calculate_mouth_aspect_ratio(self, landmarks, mouth_indices):
        """Calculate Mouth Aspect Ratio for mouth opening detection"""
        try:
            points = [landmarks[i] for i in mouth_indices]
            
            # Calculate vertical distances
            vertical1 = np.linalg.norm(np.array(points[13]) - np.array(points[19]))
            vertical2 = np.linalg.norm(np.array(points[14]) - np.array(points[18]))
            vertical3 = np.linalg.norm(np.array(points[15]) - np.array(points[17]))
            
            # Calculate horizontal distance
            horizontal = np.linalg.norm(np.array(points[12]) - np.array(points[16]))
            
            # Mouth Aspect Ratio
            mar = (vertical1 + vertical2 + vertical3) / (3.0 * horizontal)
            return mar
            
        except Exception as e:
            print(f"Error calculating MAR: {e}")
            return 0.0
    
    def calculate_head_pose(self, landmarks, image_shape):
        """Estimate head pose using facial landmarks"""
        try:
            h, w = image_shape[:2]
            
            # 3D model points (approximate)
            model_points = np.array([
                (0.0, 0.0, 0.0),             # Nose tip
                (0.0, -330.0, -65.0),        # Chin
                (-225.0, 170.0, -135.0),     # Left eye left corner
                (225.0, 170.0, -135.0),      # Right eye right corner
                (-150.0, -150.0, -125.0),    # Left Mouth corner
                (150.0, -150.0, -125.0)      # Right mouth corner
            ])
            
            # 2D image points from landmarks
            image_points = np.array([
                landmarks[1],   # Nose tip
                landmarks[152], # Chin
                landmarks[226], # Left eye left corner
                landmarks[446], # Right eye right corner
                landmarks[57],  # Left mouth corner
                landmarks[287]  # Right mouth corner
            ], dtype="double")
            
            # Camera matrix approximation
            focal_length = w
            center = (w/2, h/2)
            camera_matrix = np.array([
                [focal_length, 0, center[0]],
                [0, focal_length, center[1]],
                [0, 0, 1]
            ], dtype="double")
            
            # Assume no lens distortion
            dist_coeffs = np.zeros((4,1))
            
            # Solve PnP
            success, rotation_vector, translation_vector = cv2.solvePnP(
                model_points, image_points, camera_matrix, dist_coeffs,
                flags=cv2.SOLVEPNP_ITERATIVE
            )
            
            if success:
                # Calculate head tilt from rotation vector
                rmat, _ = cv2.Rodrigues(rotation_vector)
                angles, _, _, _, _, _ = cv2.RQDecomp3x3(rmat)
                
                head_tilt = angles[0]  # Pitch (nodding)
                head_turn = angles[1]  # Yaw (shaking)
                
                return {
                    'tilt': abs(head_tilt),
                    'turn': abs(head_turn),
                    'rotation_vector': rotation_vector,
                    'translation_vector': translation_vector
                }
            
        except Exception as e:
            print(f"Error calculating head pose: {e}")
        
        return {'tilt': 0, 'turn': 0}
    
    def extract_facial_features(self, landmarks, image_shape):
        """Extract comprehensive facial features for concentration analysis"""
        # Eye landmarks (MediaPipe indices)
        left_eye_indices = [33, 7, 163, 144, 145, 153, 154, 155]
        right_eye_indices = [362, 382, 381, 380, 374, 373, 390, 249]
        mouth_indices = [78, 95, 88, 178, 87, 14, 317, 402, 324, 308]
        
        features = {}
        
        # Eye features
        features['left_ear'] = self.calculate_eye_aspect_ratio(landmarks, left_eye_indices)
        features['right_ear'] = self.calculate_eye_aspect_ratio(landmarks, right_eye_indices)
        features['avg_ear'] = (features['left_ear'] + features['right_ear']) / 2.0
        
        # Mouth features
        features['mar'] = self.calculate_mouth_aspect_ratio(landmarks, mouth_indices)
        
        # Head pose features
        head_pose = self.calculate_head_pose(landmarks, image_shape)
        features['head_tilt'] = head_pose['tilt']
        features['head_turn'] = head_pose['turn']
        
        # Blink detection
        features['is_blinking'] = features['avg_ear'] < self.eye_ar_threshold
        
        # Mouth open detection
        features['is_mouth_open'] = features['mar'] > self.mouth_ar_threshold
        
        return features
    
    def calculate_concentration_score(self, features):
        """Calculate concentration score based on multiple facial features"""
        score = 0
        signals = 0
        
        # Eye aspect ratio contribution (30%)
        if features['avg_ear'] > self.eye_ar_threshold:
            score += 30
            signals += 1
        
        # Mouth aspect ratio contribution (25%)
        if features['mar'] < self.mouth_ar_threshold:
            score += 25
            signals += 1
        
        # Head stability contribution (25%)
        if features['head_tilt'] < 15 and features['head_turn'] < 15:
            score += 25
            signals += 1
        
        # No blinking or mouth opening (20%)
        if not features['is_blinking'] and not features['is_mouth_open']:
            score += 20
            signals += 1
        
        # Normalize score
        normalized_score = min(score, 100)
        
        # Apply temporal smoothing
        if signals >= 2:
            self.focus_frames = min(self.focus_frames + 1, 30)
        else:
            self.focus_frames = max(self.focus_frames - 2, 0)
        
        # Final score with momentum
        final_score = (normalized_score * 0.7) + (self.focus_frames / 30.0 * 100 * 0.3)
        
        return min(final_score, 100)
    
    def process_frame(self, frame):
        """Process a single frame and return concentration analysis"""
        try:
            # Convert BGR to RGB
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            
            # Process with MediaPipe
            results = self.face_mesh.process(rgb_frame)
            
            if results.multi_face_landmarks:
                for face_landmarks in results.multi_face_landmarks:
                    # Extract landmarks
                    landmarks = []
                    h, w = frame.shape[:2]
                    
                    for landmark in face_landmarks.landmark:
                        x = int(landmark.x * w)
                        y = int(landmark.y * h)
                        landmarks.append((x, y))
                    
                    # Extract facial features
                    features = self.extract_facial_features(landmarks, frame.shape)
                    
                    # Calculate concentration score
                    concentration_score = self.calculate_concentration_score(features)
                    self.concentration_score = concentration_score
                    
                    # Update session data
                    session_entry = {
                        'timestamp': datetime.now().isoformat(),
                        'concentration_score': concentration_score,
                        'features': features,
                        'frame_count': len(self.session_data) + 1
                    }
                    self.session_data.append(session_entry)
                    
                    # Check for distractions
                    if concentration_score < 50:
                        self.distraction_count += 1
                    
                    return {
                        'success': True,
                        'concentration_score': int(concentration_score),
                        'features': features,
                        'landmarks': landmarks,
                        'status': 'Focused' if concentration_score > 70 else 
                                 'Moderate' if concentration_score > 50 else 
                                 'Distracted',
                        'session_stats': {
                            'total_frames': len(self.session_data),
                            'distraction_count': self.distraction_count,
                            'average_score': np.mean([d['concentration_score'] for d in self.session_data]) if self.session_data else 0
                        }
                    }
            
            return {
                'success': False,
                'concentration_score': 0,
                'status': 'No face detected',
                'session_stats': {
                    'total_frames': len(self.session_data),
                    'distraction_count': self.distraction_count,
                    'average_score': np.mean([d['concentration_score'] for d in self.session_data]) if self.session_data else 0
                }
            }
            
        except Exception as e:
            print(f"Error processing frame: {e}")
            return {
                'success': False,
                'error': str(e),
                'concentration_score': 0,
                'status': 'Error'
            }
    
    def get_session_summary(self):
        """Get comprehensive session summary"""
        if not self.session_data:
            return {
                'total_frames': 0,
                'average_concentration': 0,
                'peak_concentration': 0,
                'distraction_count': 0,
                'focus_percentage': 0,
                'session_duration': 0
            }
        
        scores = [entry['concentration_score'] for entry in self.session_data]
        focused_frames = len([score for score in scores if score > 70])
        
        return {
            'total_frames': len(self.session_data),
            'average_concentration': np.mean(scores),
            'peak_concentration': np.max(scores),
            'distraction_count': self.distraction_count,
            'focus_percentage': (focused_frames / len(scores)) * 100,
            'session_duration': len(self.session_data) / 30  # Assuming 30 FPS
        }
    
    def reset_session(self):
        """Reset current session data"""
        self.session_data = []
        self.distraction_count = 0
        self.concentration_score = 0
        self.focus_frames = 0
    
    def save_session_data(self, filename=None):
        """Save session data to JSON file"""
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"session_{timestamp}.json"
        
        data = {
            'session_summary': self.get_session_summary(),
            'frame_data': self.session_data,
            'timestamp': datetime.now().isoformat()
        }
        
        with open(filename, 'w') as f:
            json.dump(data, f, indent=2)
        
        return filename

# Singleton instance
concentration_model = AdvancedConcentrationModel()