from flask import Flask, render_template, redirect, url_for, request, flash
from flask_login import LoginManager, login_user, login_required, logout_user, current_user, UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import os
import cv2
import numpy as np
from datetime import datetime
from PIL import Image
import random

app = Flask(__name__)
app.secret_key = 'logalyze-secret-key-2025'
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# Create directories
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Simple in-memory storage for demo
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

def send_alert_email(brand_email, product_details):
    '''Mock email function - replace with real implementation'''
    print(f'Alert sent to {brand_email}: {product_details}')
    return True

class LogoAnalyzer:
    '''Advanced logo analyzer with rule-based detection'''
    
    def analyze_logo(self, image_path):
        try:
            # Load and validate image
            if not os.path.exists(image_path):
                return self._error_result('Image file not found')
            
            img = cv2.imread(image_path)
            if img is None:
                return self._error_result('Could not load image file')
            
            img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            
            # Perform comprehensive analysis
            color_analysis = self._analyze_colors(img_rgb)
            edge_analysis = self._analyze_edges(img)
            quality_analysis = self._analyze_quality(img)
            
            # Calculate fake probability using multiple factors
            fake_score = self._calculate_fake_probability(color_analysis, edge_analysis, quality_analysis)
            
            # Determine final result
            if fake_score > 65:
                result = 'Fake'
                confidence = fake_score
                message = f'High probability of counterfeit detected ({confidence:.1f}% confidence)'
            elif fake_score < 35:
                result = 'Genuine'
                confidence = 100 - fake_score
                message = f'Logo appears authentic ({confidence:.1f}% confidence)'
            else:
                result = 'Uncertain' 
                confidence = 60 + random.randint(-10, 10)
                message = f'Analysis inconclusive ({confidence:.1f}% confidence)'
                
            return {
                'prediction': result,
                'confidence': confidence,
                'probabilities': {
                    'Genuine': max(0, 100 - fake_score),
                    'Fake': min(100, fake_score)
                },
                'message': message,
                'feature_analysis': {
                    'color_analysis': color_analysis,
                    'edge_analysis': edge_analysis,
                    'quality_analysis': quality_analysis
                }
            }
            
        except Exception as e:
            return self._error_result(f'Analysis failed: {str(e)}')
    
    def _error_result(self, message):
        return {
            'prediction': 'Error',
            'confidence': 0,
            'probabilities': {'Genuine': 50.0, 'Fake': 50.0},
            'message': message,
            'feature_analysis': {}
        }
    
    def _analyze_colors(self, img):
        '''Comprehensive color analysis'''
        try:
            hsv = cv2.cvtColor(img, cv2.COLOR_RGB2HSV)
            
            # Calculate histograms
            hist_h = cv2.calcHist([hsv], [0], None, [180], [0, 180])
            hist_s = cv2.calcHist([hsv], [1], None, [256], [0, 256])
            hist_v = cv2.calcHist([hsv], [2], None, [256], [0, 256])
            
            # Extract color metrics
            color_variety = len(np.where(hist_h > hist_h.max() * 0.05)[0])
            avg_saturation = float(np.mean(hsv[:,:,1]))
            avg_brightness = float(np.mean(hsv[:,:,2]))
            dominant_hue = int(np.argmax(hist_h))
            dominant_saturation = int(np.argmax(hist_s))
            dominant_brightness = int(np.argmax(hist_v))
            
            return {
                'color_variety': color_variety,
                'avg_saturation': avg_saturation,
                'avg_brightness': avg_brightness,
                'dominant_hue': dominant_hue,
                'dominant_saturation': dominant_saturation,
                'dominant_brightness': dominant_brightness
            }
        except:
            return {'error': 'Color analysis failed'}
    
    def _analyze_edges(self, img):
        '''Edge detection and sharpness analysis'''
        try:
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            edges = cv2.Canny(gray, 50, 150)
            
            # Calculate edge metrics
            edge_pixels = int(np.sum(edges > 0))
            total_pixels = edges.size
            edge_density = float(edge_pixels / total_pixels)
            sharpness_score = float(cv2.Laplacian(gray, cv2.CV_64F).var())
            
            return {
                'edge_density': edge_density,
                'edge_pixels': edge_pixels,
                'sharpness_score': sharpness_score
            }
        except:
            return {'error': 'Edge analysis failed'}
    
    def _analyze_quality(self, img):
        '''Image quality and compression analysis'''
        try:
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            
            # Quality metrics
            contrast = float(gray.std())
            mean_brightness = float(gray.mean())
            noise_level = float(cv2.meanStdDev(gray)[1][0][0])
            blur_measure = float(cv2.Laplacian(gray, cv2.CV_64F).var())
            
            return {
                'contrast': contrast,
                'mean_brightness': mean_brightness,
                'noise_level': noise_level,
                'blur_measure': blur_measure
            }
        except:
            return {'error': 'Quality analysis failed'}
    
    def _calculate_fake_probability(self, color_analysis, edge_analysis, quality_analysis):
        '''Calculate fake probability based on multiple heuristics'''
        fake_score = 0
        
        # Color-based indicators (check for anomalies)
        if color_analysis.get('avg_saturation', 128) < 40:  # Very desaturated
            fake_score += 20
        elif color_analysis.get('avg_saturation', 128) > 240:  # Oversaturated
            fake_score += 25
            
        if color_analysis.get('avg_brightness', 128) < 30:  # Too dark
            fake_score += 15
        elif color_analysis.get('avg_brightness', 128) > 250:  # Too bright
            fake_score += 15
            
        if color_analysis.get('color_variety', 10) < 3:  # Too few colors
            fake_score += 20
        elif color_analysis.get('color_variety', 10) > 50:  # Too many colors
            fake_score += 15
        
        # Edge-based indicators (logos should have clear edges)
        if edge_analysis.get('sharpness_score', 100) < 50:  # Very blurry
            fake_score += 30
        elif edge_analysis.get('edge_density', 0.1) < 0.03:  # Too few edges
            fake_score += 25
        elif edge_analysis.get('edge_density', 0.1) > 0.3:  # Too many edges (noisy)
            fake_score += 20
        
        # Quality-based indicators
        if quality_analysis.get('contrast', 50) < 25:  # Low contrast
            fake_score += 25
        if quality_analysis.get('noise_level', 20) > 60:  # High noise
            fake_score += 20
        if quality_analysis.get('blur_measure', 100) < 40:  # Too blurry
            fake_score += 15
        
        # Add some randomness for demonstration (remove in production)
        fake_score += random.randint(-5, 15)
        
        return max(0, min(100, fake_score))

# Initialize analyzer
logo_analyzer = LogoAnalyzer()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        
        if not username or not password:
            flash('Please fill in all fields', 'error')
        elif username in users:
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
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        
        if username in users and check_password_hash(users[username]['password'], password):
            user_obj = User(username, users[username]['id'])
            login_user(user_obj)
            flash('Login successful!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password', 'error')
    
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out', 'info')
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
        
        if not file or file.filename == '':
            flash('Please select an image file', 'error')
            return redirect(url_for('analyze'))
        
        if file and file.filename:
            # Secure filename and save
            filename = secure_filename(file.filename)
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_')
            unique_filename = timestamp + filename
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
            
            try:
                file.save(filepath)
                
                # Analyze the logo
                analysis_result = logo_analyzer.analyze_logo(filepath)
                
                result = analysis_result['prediction']
                confidence = analysis_result['confidence']
                
                # Save analysis to user history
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
                
                # Send alert if fake detected with high confidence
                if result == 'Fake' and confidence > 75:
                    try:
                        send_alert_email('brand@example.com', f'High-confidence fake logo detected: {filename}')
                    except:
                        pass  # Don't fail if email sending fails
                
                # Render results
                return render_template('enhanced_results.html', 
                                     result=result, 
                                     confidence=confidence,
                                     prediction_details=analysis_result,
                                     feature_analysis=analysis_result.get('feature_analysis', {}),
                                     image_path=filepath)
                
            except Exception as e:
                flash(f'Error processing image: {str(e)}', 'error')
                # Clean up file if it was saved
                if os.path.exists(filepath):
                    os.remove(filepath)
                return redirect(url_for('analyze'))
    
    return render_template('analyze.html')

@app.errorhandler(404)
def not_found_error(error):
    return render_template('404.html'), 404

@app.errorhandler(500)
def internal_error(error):
    return render_template('500.html'), 500

if __name__ == '__main__':
    # Create a demo user for testing
    if 'demo' not in users:
        users['demo'] = {
            'id': 1,
            'password': generate_password_hash('demo123')
        }
    
    print('='*50)
    print('🚀 LOGALYZE - AI Logo Detection System')
    print('='*50)
    print('✅ Demo User: username=demo, password=demo123')
    print('✅ Upload logo images for instant analysis')
    print('✅ Get detailed feature analysis and confidence scores')
    print('✅ View your analysis history in the dashboard')
    print('='*50)
    app.run(debug=True, host='127.0.0.1', port=5000)
