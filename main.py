import os
from fastapi import FastAPI, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session, joinedload
from typing import List, Optional
from pydantic import BaseModel

from models import SessionLocal, Image, Person, init_db
from scanner import scan_directory

app = FastAPI(title="AI Photo Organizer")

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

class PersonSchema(BaseModel):
    id: int
    name: str

    class Config:
        from_attributes = True

class ImageSchema(BaseModel):
    id: int
    filename: str
    filepath: str
    size_bytes: int
    media_type: str
    thumbnail_path: Optional[str]
    blur_score: float
    is_blurry: bool
    category: Optional[str]
    is_favorite: bool
    is_duplicate: bool
    duplicate_of: Optional[int]
    people: List[PersonSchema] = []

    class Config:
        from_attributes = True

@app.on_event("startup")
def startup_event():
    init_db()

@app.get("/api/images", response_model=List[ImageSchema])
def get_images(
    category: Optional[str] = None, 
    is_favorite: Optional[bool] = None,
    is_duplicate: Optional[bool] = None,
    is_blurry: Optional[bool] = None,
    person_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    query = db.query(Image).options(joinedload(Image.people))
    if category:
        query = query.filter(Image.category == category)
    if is_favorite is not None:
        query = query.filter(Image.is_favorite == is_favorite)
    if is_duplicate is not None:
        query = query.filter(Image.is_duplicate == is_duplicate)
    if is_blurry is not None:
        query = query.filter(Image.is_blurry == is_blurry)
    if person_id is not None:
        query = query.filter(Image.people.any(Person.id == person_id))
        
    return query.all()

@app.get("/api/people", response_model=List[PersonSchema])
def get_people(db: Session = Depends(get_db)):
    return db.query(Person).all()

@app.get("/api/categories")
def get_categories(db: Session = Depends(get_db)):
    categories = db.query(Image.category).distinct().all()
    return [c[0] for c in categories if c[0] is not None]

@app.post("/api/scan")
def trigger_scan():
    target_dir = r"c:\Users\ADARSH\OneDrive\Documents\Custom Office Templates\Desktop"
    scan_directory(target_dir)
    return {"message": "Scan completed"}

@app.get("/api/image_file/{image_id}")
def get_image_file(image_id: int, request: Request, db: Session = Depends(get_db)):
    image = db.query(Image).filter(Image.id == image_id).first()
    if not image or not os.path.exists(image.filepath):
        raise HTTPException(status_code=404, detail="Image not found")
    
    # Let FileResponse handle ranges for video playback
    return FileResponse(image.filepath)

@app.get("/api/thumbnail/{image_id}")
def get_thumbnail(image_id: int, db: Session = Depends(get_db)):
    image = db.query(Image).filter(Image.id == image_id).first()
    if not image:
        raise HTTPException(status_code=404, detail="Image not found")
    
    if image.media_type == 'video' and image.thumbnail_path and os.path.exists(image.thumbnail_path):
        return FileResponse(image.thumbnail_path)
    
    # Fallback to returning the image itself
    if os.path.exists(image.filepath):
        return FileResponse(image.filepath)
    raise HTTPException(status_code=404, detail="Thumbnail not found")

@app.put("/api/images/{image_id}/favorite")
def toggle_favorite(image_id: int, is_favorite: bool, db: Session = Depends(get_db)):
    image = db.query(Image).filter(Image.id == image_id).first()
    if not image:
        raise HTTPException(status_code=404, detail="Image not found")
    image.is_favorite = is_favorite
    db.commit()
    return {"message": "Updated"}

@app.delete("/api/images/{image_id}")
def delete_image(image_id: int, db: Session = Depends(get_db)):
    image = db.query(Image).filter(Image.id == image_id).first()
    if not image:
        raise HTTPException(status_code=404, detail="Image not found")
    
    # Optional: Delete actual file from disk
    try:
        if os.path.exists(image.filepath):
            os.remove(image.filepath)
    except Exception as e:
        print(f"Failed to delete file {image.filepath}: {e}")
        
    db.delete(image)
    db.commit()
    return {"message": "Deleted"}

app.mount("/", StaticFiles(directory="static", html=True), name="static")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
