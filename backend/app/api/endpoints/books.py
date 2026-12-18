import os
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, BackgroundTasks
from sqlalchemy.orm import Session

from ...models import schemas
from ...models.database import Book, BookStatus, Concept
from ...services.book_processing_service import book_processing_service
from ..dependencies import get_db, get_current_user, require_admin
from ...config import settings

# Phase 1.5 (global library): every authenticated user reads the same book
# library; mutations (upload/pause/resume/retry/delete) are admin-only via
# require_admin. Lookups are therefore NOT owner-filtered anywhere here.
router = APIRouter()


def _get_book_or_404(book_id: UUID, db: Session) -> Book:
    book = db.query(Book).filter(Book.id == str(book_id)).first()
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")
    return book

ACTIVE_PROCESSING_STATUSES = {
    BookStatus.PENDING,
    BookStatus.EXTRACTING,
    BookStatus.ANALYZING,
    BookStatus.EMBEDDING,
}


def _book_dict(b: Book) -> dict:
    return {
        "id": str(b.id),
        "title": b.title,
        "author": b.author,
        "filename": (b.metadata_ or {}).get("original", b.filename),
        "active": (b.metadata_ or {}).get("active", True),
        "index_entries": len((b.metadata_ or {}).get("index", [])),
        "file_type": b.file_type,
        "file_size_bytes": b.file_size_bytes,
        "status": b.status.value if b.status else "pending",
        "processing_step": b.processing_step,
        "total_chunks": b.total_chunks,
        "total_concepts": b.total_concepts,
        "processing_error": b.processing_error,
        "chapters_total": b.chapters_total or 0,
        "chapters_processed": b.chapters_processed or 0,
        "progress": b.progress or 0,
        "uploaded_at": b.uploaded_at.isoformat() if b.uploaded_at else None,
        "processed_at": b.processed_at.isoformat() if b.processed_at else None,
    }


@router.post("/upload", response_model=schemas.BookUploadResponse)
async def upload_book(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    title: str = Form(...),
    author: str = Form(None),
    index_only: bool = Form(False),
    current_user: schemas.User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Upload a book for processing (admin-only)."""
    # Validate file type
    ext = file.filename.rsplit(".", 1)[-1].lower() if file.filename else ""
    if ext not in ("pdf", "epub", "txt"):
        raise HTTPException(status_code=400, detail="Unsupported file type. Use PDF, EPUB, or TXT.")

    # Validate file size
    file_content = await file.read()
    if len(file_content) > settings.MAX_BOOK_SIZE_MB * 1024 * 1024:
        raise HTTPException(status_code=400, detail=f"File too large. Max {settings.MAX_BOOK_SIZE_MB}MB.")

    # Save file to disk
    upload_dir = os.path.join(settings.UPLOAD_DIR, str(current_user.id))
    os.makedirs(upload_dir, exist_ok=True)
    import uuid
    import hashlib
    filename = f"{uuid.uuid4()}.{ext}"
    file_path = os.path.join(upload_dir, filename)
    with open(file_path, "wb") as f:
        f.write(file_content)

    # Create book record
    book = Book(
        owner_id=current_user.id,
        title=title,
        author=author,
        filename=filename,
        metadata_={"index_only": index_only, "original": os.path.basename(file.filename), "sha256": hashlib.sha256(file_content).hexdigest(),
                   "active": db.query(Book).filter_by(title=title, status=BookStatus.COMPLETED).first() is None},
        file_type=ext,
        file_size_bytes=len(file_content),
        status=BookStatus.PENDING,
    )
    db.add(book)
    db.commit()
    db.refresh(book)

    # Trigger background processing
    background_tasks.add_task(
        book_processing_service.process_book,
        book.id,
        file_path,
        db,
    )

    return {"id": str(book.id), "status": "pending", "message": "Book uploaded. Processing started."}


@router.get("/")
async def list_books(
    current_user: schemas.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List all books in the global library."""
    books = db.query(Book).order_by(Book.uploaded_at.desc()).all()
    return [_book_dict(b) for b in books]


@router.post("/{book_id}/pause")
async def pause_book(
    book_id: UUID,
    current_user: schemas.User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Stop an actively processing book (admin-only). It can be resumed later."""
    book = _get_book_or_404(book_id, db)

    if book.status not in ACTIVE_PROCESSING_STATUSES:
        raise HTTPException(status_code=400, detail="Book is not currently being processed")

    cancelled = book_processing_service.pause_book(str(book_id))
    if not cancelled:
        # Task not found in registry (may have just finished) — set PAUSED directly
        book.status = BookStatus.PAUSED
        book.processing_step = f"Paused at chapter {book.chapters_processed} of {book.chapters_total}"
        db.commit()

    return {"message": "Stopping..."}


@router.post("/{book_id}/resume")
async def resume_book(
    book_id: UUID,
    background_tasks: BackgroundTasks,
    current_user: schemas.User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Resume processing a paused book from its last checkpoint (admin-only)."""
    book = _get_book_or_404(book_id, db)

    if book.status != BookStatus.PAUSED:
        raise HTTPException(status_code=400, detail="Book is not paused")

    # Pass IDs only — the background task creates its own DB session.
    # The file lives under the UPLOADER's dir, which may differ from the
    # acting admin now that the library is global.
    background_tasks.add_task(
        book_processing_service.resume_book,
        str(book_id),
        str(book.owner_id),
    )
    return {"message": "Resuming..."}


@router.post("/{book_id}/retry")
async def retry_book(
    book_id: UUID,
    background_tasks: BackgroundTasks,
    current_user: schemas.User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Delete all extracted data and reprocess the book from scratch (admin-only)."""
    book = _get_book_or_404(book_id, db)

    if book.status not in {BookStatus.FAILED, BookStatus.PAUSED}:
        raise HTTPException(status_code=400, detail="Book must be failed or paused to retry")

    background_tasks.add_task(
        book_processing_service.retry_book,
        str(book_id),
        str(book.owner_id),
    )
    return {"message": "Retrying from scratch..."}


@router.get("/{book_id}")
async def get_book(
    book_id: UUID,
    current_user: schemas.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get book details including processing status."""
    book = _get_book_or_404(book_id, db)
    return _book_dict(book)


@router.get("/{book_id}/concepts")
async def get_book_concepts(
    book_id: UUID,
    current_user: schemas.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List extracted concepts for a book."""
    _get_book_or_404(book_id, db)

    concepts = (
        db.query(Concept)
        .filter(Concept.book_id == book_id)
        .order_by(Concept.name)
        .all()
    )
    return [
        {
            "id": str(c.id),
            "name": c.name,
            "definition": c.definition,
            "chapter_source": c.chapter_source,
            "page_range": c.page_range,
            "examples": c.examples,
            "actionable_questions": c.actionable_questions,
            "section_relevance": c.section_relevance,
            "tags": c.tags,
        }
        for c in concepts
    ]


@router.delete("/{book_id}")
async def delete_book(
    book_id: UUID,
    current_user: schemas.User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Delete a book and all its chunks/concepts (admin-only)."""
    book = _get_book_or_404(book_id, db)

    # Delete file from disk — stored under the UPLOADER's dir, not the admin's
    file_path = os.path.join(settings.UPLOAD_DIR, str(book.owner_id), book.filename)
    if os.path.exists(file_path):
        os.remove(file_path)

    db.delete(book)
    db.commit()
    return {"message": "Book deleted"}


@router.post("/{book_id}/activate")
def activate_edition(book_id: UUID, current_user=Depends(require_admin), db: Session = Depends(get_db)):
    """Switch active editions atomically. A rollback reactivates the previous ID."""
    book = _get_book_or_404(book_id, db)
    editions = db.query(Book).filter_by(title=book.title).order_by(Book.id).with_for_update().all()
    if book.status != BookStatus.COMPLETED:
        raise HTTPException(409, "La edición todavía no se completó.")
    for edition in editions:
        edition.metadata_ = {**(edition.metadata_ or {}), "active": edition.id == book.id}
    db.commit()
    return {"active": str(book_id)}
