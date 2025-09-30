from flask import Flask, render_template, redirect, url_for, request, flash
from flask_login import LoginManager, login_user, login_required, logout_user, current_user, UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import os
import cv2
import numpy as np
from datetime import datetime
from PIL import Image
from utils.email_sender import send_alert_email

app = Flask(__name__)
app.secret_key = 'your-secret-key-here'
app.config['UPLOAD_FOLDER'] = 'static/uploads'

# Create directories
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Simple in-memory storage
users = {}
analyses = {}

# Flask-Login setup
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

class User(UserMixin):
    def __init__(self, username, id):
        self.id = str(id)
        self.username = username

@login_manager.user_loader
def load_user(user_id):
    for username, user_data in users.items():
        if str(user_data['id']) == user_id:
            return User(username, user_data['id'])
    return None

class BasicLogoAnalyzer:
    '''Basic logo analyzer that works without training'''
    
    def analyze_logo(self, image_path):
        try:
            # Load image
            img = cv2.imread(image_path)
            img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            
            # Extract features
            color_analysis = self._analyze_colors(img_rgb)
            edge_analysis = self._analyze_edges(img)
            quality_analysis = self._analyze_quality(img)
            
            # Simple rule-based detection
            fake_score = self._calculate_fake_probability(color_analysis, edge_analysis, quality_analysis)
            
            # Determine result
            if fake_score > 60:
                result = 'Fake'
                confidence = fake_score
            else:
                result = 'Genuine'
                confidence = 100 - fake_score
                
            return {
                'prediction': result,
                'confidence': confidence,
                'probabilities': {
                    'Genuine': 100 - fake_score,
                    'Fake': fake_score
                },
                'message': f'Analysis: {result} with {confidence:.1f}% confidence (Basic Analysis)',
                'feature_analysis': {
                    'color_analysis': color_analysis,
                    'edge_analysis': edge_analysis,
                    'quality_analysis': quality_analysis
                }
            }
            
        except Exception as e:
            return {
                'prediction': 'Error',
                'confidence': 0,
                'message': f'Error analyzing image: {str(e)}'
            }
    
    def _analyze_colors(self, img):
        '''Analyze color distribution'''
        hsv = cv2.cvtColor(img, cv2.COLOR_RGB2HSV)
        
        # Color variety and distribution
        hist_h = cv2.calcHist([hsv], [0], None, [180], [0, 180])
        hist_s = cv2.calcHist([hsv], [1], None, [256], [0, 256])
        hist_v = cv2.calcHist([hsv], [2], None, [256], [0, 256])
        
        color_variety = len(np.where(hist_h > hist_h.max() * 0.05)[0])
        avg_saturation = np.mean(hsv[:,:,1])
        avg_brightness = np.mean(hsv[:,:,2])
        
        return {
            'color_variety': color_variety,
            'avg_saturation': float(avg_saturation),
            'avg_brightness': float(avg_brightness),
            'dominant_hue': int(np.argmax(hist_h)),
            'dominant_saturation': int(np.argmax(hist_s)),
            'dominant_brightness': int(np.argmax(hist_v))
        }
    
    def _analyze_edges(self, img):
        '''Analyze edge characteristics'''
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray, 50, 150)
        
        edge_pixels = np.sum(edges > 0)
        total_pixels = edges.size
        edge_density = edge_pixels / total_pixels
        sharpness = cv2.Laplacian(gray, cv2.CV_64F).var()
        
        return {
            'edge_density': float(edge_density),
            'sharpness_score': float(sharpness),
            'edge_pixels': int(edge_pixels)
        }
    
    def _analyze_quality(self, img):
        '''Analyze image quality indicators'''
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        
        # Quality metrics
        contrast = gray.std()
        mean_brightness = gray.mean()
        noise_level = cv2.meanStdDev(gray)[1][0][0]
        
        # Check for compression artifacts
        blur_measure = cv2.Laplacian(gray, cv2.CV_64F).var()
        
        return {
            'contrast': float(contrast),
            'mean_brightness': float(mean_brightness),
            'noise_level': float(noise_level),
            'blur_measure': float(blur_measure)
        }
    
    def _calculate_fake_probability(self, color_analysis, edge_analysis, quality_analysis):
        '''Calculate probability that logo is fake based on heuristics'''
        fake_score = 0
        
        # Color-based indicators
        if color_analysis['avg_saturation'] < 50:  # Very low saturation
            fake_score += 15
        if color_analysis['avg_saturation'] > 200:  # Oversaturated
            fake_score += 20
        
        # Edge-based indicators
        if edge_analysis['sharpness_score'] < 100:  # Very blurry
            fake_score += 25
        if edge_analysis['edge_density'] < 0.05:  # Too few edges
            fake_score += 15
        
        # Quality-based indicators
        if quality_analysis['contrast'] < 30:  # Low contrast
            fake_score += 20
        if quality_analysis['noise_level'] > 50:  # High noise
            fake_score += 15
        if quality_analysis['blur_measure'] < 50:  # Too blurry
            fake_score += 10
        
        # Random factor for demonstration
        import random
        fake_score += random.randint(-10, 10)
        
        return max(0, min(100, fake_score))

# Initialize analyzer
logo_analyzer = BasicLogoAnalyzer()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        if username in users:
            flash('Username already exists', 'error')
        else:
            user_id = len(users) + 1
            users[username] = {
                'id': user_id,
                'password': generate_password_hash(password)
            }
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('login'))
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        if username in users and check_password_hash(users[username]['password'], password):
            user_obj = User(username, users[username]['id'])
            login_user(user_obj)
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid credentials', 'error')
    
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

@app.route('/dashboard')
@login_required
def dashboard():
    user_analyses = analyses.get(current_user.id, [])
    return render_template('dashboard.html', analyses=user_analyses)

@app.route('/analyze', methods=['GET', 'POST'])
@login_required
def analyze():
    if request.method == 'POST':
        file = request.files.get('product_image')
        
        if file and file.filename:
            filename = secure_filename(file.filename)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)
            
            # Analyze with basic method
            analysis_result = logo_analyzer.analyze_logo(filepath)
            
            result = analysis_result['prediction']
            confidence = analysis_result['confidence']
            
            # Save analysis
            if current_user.id not in analyses:
                analyses[current_user.id] = []
            
            analysis_data = {
                'product_image': filepath,
                'result': result,
                'confidence': confidence,
                'prediction_details': analysis_result,
                'feature_analysis': analysis_result.get('feature_analysis', {}),
                'timestamp': datetime.utcnow(),
                '_id': {'generation_time': datetime.utcnow()}
            }
            
            analyses[current_user.id].append(analysis_data)
            
            # Send alert if fake detected
            if result == 'Fake' and confidence > 70:
                send_alert_email('brand@example.com', f'Potential fake logo detected: {filename}')
            
            return render_template('enhanced_results.html', 
                                 result=result, 
                                 confidence=confidence,
                                 prediction_details=analysis_result,
                                 feature_analysis=analysis_result.get('feature_analysis', {}),
                                 image_path=filepath)
    
    return render_template('analyze.html')

if __name__ == '__main__':
    print('Starting Logalyze Basic Version...')
    print('This version uses rule-based detection without machine learning training.')
    print('For more accurate results, train the ML model using train_model.py')
    app.run(debug=True)
