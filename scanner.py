import os
import cv2
from PIL import Image as PILImage
import imagehash
from datetime import datetime
from models import SessionLocal, Image, Person, init_db

# Load OpenCV's pre-trained face detection cascade
# We use haarcascade_frontalface_default.xml which is included in cv2
face_cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
face_cascade = cv2.CascadeClassifier(face_cascade_path)

def detect_faces(image_path):
    """Returns number of faces detected."""
    try:
        img = cv2.imread(image_path)
        if img is None:
            return 0
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        # Detect faces
        faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(30, 30))
        return len(faces)
    except Exception as e:
        print(f"Error detecting faces in {image_path}: {e}")
        return 0

def extract_video_thumbnail(video_path, thumbnail_path):
    """Extracts a frame from the video and saves it as a thumbnail."""
    try:
        cap = cv2.VideoCapture(video_path)
        success, frame = cap.read()
        if success:
            cv2.imwrite(thumbnail_path, frame)
        cap.release()
        return success
    except Exception as e:
        print(f"Error extracting thumbnail for {video_path}: {e}")
        return False

def calculate_blur_score(filepath):
    try:
        image = cv2.imread(filepath)
        if image is None:
            return 0.0
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        fm = cv2.Laplacian(gray, cv2.CV_64F).var()
        return float(fm)
    except Exception as e:
        print(f"Error checking blur for {filepath}: {e}")
        return 0.0

def calculate_phash(filepath):
    try:
        img = PILImage.open(filepath)
        return str(imagehash.phash(img))
    except Exception as e:
        print(f"Error calculating hash for {filepath}: {e}")
        return None

def get_or_create_person(db, name):
    person = db.query(Person).filter(Person.name == name).first()
    if not person:
        person = Person(name=name)
        db.add(person)
        db.commit()
        db.refresh(person)
    return person

def scan_directory(directory_path):
    print(f"Scanning directory: {directory_path}")
    db = SessionLocal()
    init_db()

    valid_image_exts = {".jpg", ".jpeg", ".png", ".webp"}
    valid_video_exts = {".mp4", ".mov", ".avi", ".mkv"}
    
    # Ensure thumbnail directory exists
    thumbnail_dir = os.path.join(os.path.dirname(__file__), "static", "thumbnails")
    os.makedirs(thumbnail_dir, exist_ok=True)
    
    for root, dirs, files in os.walk(directory_path):
        for file in files:
            ext = os.path.splitext(file)[1].lower()
            is_image = ext in valid_image_exts
            is_video = ext in valid_video_exts
            
            if is_image or is_video:
                filepath = os.path.join(root, file)
                
                existing = db.query(Image).filter(Image.filepath == filepath).first()
                if existing:
                    continue
                
                print(f"Processing: {filepath}")
                
                stats = os.stat(filepath)
                size_bytes = stats.st_size
                
                media_type = "video" if is_video else "image"
                thumbnail_path = None
                analysis_path = filepath
                
                if is_video:
                    thumb_name = f"thumb_{os.path.basename(filepath)}.jpg"
                    thumbnail_path = os.path.join(thumbnail_dir, thumb_name)
                    if extract_video_thumbnail(filepath, thumbnail_path):
                        analysis_path = thumbnail_path # Use thumbnail for analysis
                    else:
                        thumbnail_path = None
                        analysis_path = None
                
                blur_score = 0.0
                phash = None
                num_faces = 0
                
                if analysis_path:
                    blur_score = calculate_blur_score(analysis_path)
                    phash = calculate_phash(analysis_path)
                    num_faces = detect_faces(analysis_path)
                
                is_blurry = blur_score < 100.0 if media_type == 'image' else False
                
                category = "Videos" if is_video else "Other"
                if is_image:
                    fname_lower = file.lower()
                    if "screenshot" in fname_lower:
                        category = "Screenshots"
                    elif "img" in fname_lower or "dsc" in fname_lower:
                        category = "Places"
                    elif "doc" in fname_lower or "scan" in fname_lower:
                        category = "Documents"
                
                is_duplicate = False
                duplicate_of = None
                if phash and media_type == 'image': # Only duplicate check for images for now
                    dup_img = db.query(Image).filter(Image.phash == phash).first()
                    if dup_img:
                        is_duplicate = True
                        duplicate_of = dup_img.id
                
                new_media = Image(
                    filename=file,
                    filepath=filepath,
                    size_bytes=size_bytes,
                    blur_score=blur_score,
                    is_blurry=is_blurry,
                    phash=phash,
                    category=category,
                    media_type=media_type,
                    thumbnail_path=thumbnail_path,
                    is_duplicate=is_duplicate,
                    duplicate_of=duplicate_of
                )
                
                # Link people if faces detected
                if num_faces > 0:
                    for i in range(num_faces):
                        person = get_or_create_person(db, f"Person {i+1}")
                        new_media.people.append(person)
                
                db.add(new_media)
                db.commit() # Commit individually to avoid memory bloat
    
    db.close()
    print("Scanning complete.")

if __name__ == "__main__":
    target_dir = r"c:\Users\ADARSH\OneDrive\Documents\Custom Office Templates\Desktop"
    scan_directory(target_dir)
