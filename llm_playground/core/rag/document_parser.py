"""Document parsing service for extracting text from various file formats."""

import hashlib
import logging
import re
from io import BytesIO
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
import asyncio
from concurrent.futures import ThreadPoolExecutor

# Document parsing libraries
import PyPDF2
from docx import Document
from ...models.rag_schemas import FileType

logger = logging.getLogger(__name__)


class DocumentChunk:
    """Represents a chunk of text extracted from a document."""
    
    def __init__(
        self,
        content: str,
        chunk_index: int,
        start_position: Optional[int] = None,
        end_position: Optional[int] = None,
        metadata: Optional[Dict[str, Any]] = None
    ):
        self.content = content.strip()
        self.chunk_index = chunk_index
        self.start_position = start_position
        self.end_position = end_position
        self.metadata = metadata or {}
        self.content_hash = self._compute_hash()
    
    def _compute_hash(self) -> str:
        """Compute SHA-256 hash of the content."""
        return hashlib.sha256(self.content.encode('utf-8')).hexdigest()
    
    def get_token_count(self) -> int:
        """Estimate token count (rough approximation: 1 token ≈ 4 characters)."""
        return max(1, len(self.content) // 4)


class DocumentParser:
    """Service for parsing documents and extracting text content."""
    
    def __init__(self, max_workers: int = 2):
        """Initialize the document parser.
        
        Args:
            max_workers: Maximum number of worker threads for parsing
        """
        self.executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="doc_parser")
        logger.info(f"Initialized DocumentParser with {max_workers} workers")
    
    async def parse_file(
        self,
        file_content: bytes,
        filename: str,
        file_type: FileType,
        chunk_size: int = 1000,
        chunk_overlap: int = 200
    ) -> Tuple[str, List[DocumentChunk], Dict[str, Any]]:
        """Parse a file and extract text content with chunking.
        
        Args:
            file_content: Raw file content as bytes
            filename: Original filename
            file_type: Type of file (PDF, DOCX, TXT)
            chunk_size: Target size for text chunks (in tokens)
            chunk_overlap: Overlap between chunks (in tokens)
            
        Returns:
            Tuple of (full_text, chunks, metadata)
            
        Raises:
            ValueError: If file type is not supported
            Exception: If parsing fails
        """
        logger.info(f"Parsing {file_type.value} file: {filename}")
        
        try:
            # Extract text based on file type
            loop = asyncio.get_event_loop()
            full_text, metadata = await loop.run_in_executor(
                self.executor,
                self._extract_text_sync,
                file_content,
                file_type,
                filename
            )
            
            # Create chunks
            chunks = self._create_chunks(
                full_text, 
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap,
                base_metadata=metadata
            )
            
            logger.info(f"Parsed {filename}: {len(full_text)} chars, {len(chunks)} chunks")
            return full_text, chunks, metadata
            
        except Exception as e:
            logger.error(f"Failed to parse {filename}: {e}")
            raise
    
    def _extract_text_sync(
        self,
        file_content: bytes,
        file_type: FileType,
        filename: str
    ) -> Tuple[str, Dict[str, Any]]:
        """Extract text from file content synchronously (runs in thread pool).
        
        Returns:
            Tuple of (extracted_text, metadata)
        """
        metadata = {
            "filename": filename,
            "file_type": file_type.value,
            "file_size": len(file_content)
        }
        
        if file_type == FileType.PDF:
            return self._extract_pdf_text(file_content, metadata)
        elif file_type == FileType.DOCX:
            return self._extract_docx_text(file_content, metadata)
        elif file_type == FileType.TXT:
            return self._extract_txt_text(file_content, metadata)
        else:
            raise ValueError(f"Unsupported file type: {file_type}")
    
    def _extract_pdf_text(self, content: bytes, metadata: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
        """Extract text from PDF content."""
        try:
            pdf_file = BytesIO(content)
            pdf_reader = PyPDF2.PdfReader(pdf_file)
            
            text_parts = []
            page_info = []
            
            for page_num, page in enumerate(pdf_reader.pages, 1):
                try:
                    page_text = page.extract_text()
                    if page_text.strip():
                        text_parts.append(page_text)
                        page_info.append({
                            "page": page_num,
                            "char_start": len("\n".join(text_parts[:-1])) + (len(text_parts) - 1),
                            "char_end": len("\n".join(text_parts)),
                            "text_length": len(page_text)
                        })
                except Exception as e:
                    logger.warning(f"Failed to extract text from page {page_num}: {e}")
                    continue
            
            full_text = "\n".join(text_parts)
            
            # Update metadata
            metadata.update({
                "total_pages": len(pdf_reader.pages),
                "pages_with_text": len(page_info),
                "page_info": page_info,
                "pdf_metadata": dict(pdf_reader.metadata) if pdf_reader.metadata else {}
            })
            
            return full_text, metadata
            
        except Exception as e:
            raise Exception(f"Failed to parse PDF: {e}")
    
    def _extract_docx_text(self, content: bytes, metadata: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
        """Extract text from DOCX content."""
        try:
            docx_file = BytesIO(content)
            doc = Document(docx_file)
            
            text_parts = []
            paragraph_info = []
            
            for para_num, paragraph in enumerate(doc.paragraphs):
                para_text = paragraph.text.strip()
                if para_text:
                    char_start = len("\n".join(text_parts))
                    if text_parts:  # Add newline separator
                        char_start += 1
                    
                    text_parts.append(para_text)
                    
                    paragraph_info.append({
                        "paragraph": para_num + 1,
                        "char_start": char_start,
                        "char_end": char_start + len(para_text),
                        "text_length": len(para_text),
                        "style": paragraph.style.name if paragraph.style else None
                    })
            
            full_text = "\n".join(text_parts)
            
            # Update metadata
            metadata.update({
                "total_paragraphs": len(doc.paragraphs),
                "paragraphs_with_text": len(paragraph_info),
                "paragraph_info": paragraph_info,
                "doc_properties": {
                    "title": doc.core_properties.title,
                    "author": doc.core_properties.author,
                    "created": str(doc.core_properties.created) if doc.core_properties.created else None,
                    "modified": str(doc.core_properties.modified) if doc.core_properties.modified else None
                }
            })
            
            return full_text, metadata
            
        except Exception as e:
            raise Exception(f"Failed to parse DOCX: {e}")
    
    def _extract_txt_text(self, content: bytes, metadata: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
        """Extract text from TXT content."""
        try:
            # Try different encodings
            encodings = ['utf-8', 'utf-8-sig', 'latin1', 'cp1252']
            
            for encoding in encodings:
                try:
                    text = content.decode(encoding)
                    metadata["encoding"] = encoding
                    break
                except UnicodeDecodeError:
                    continue
            else:
                raise Exception("Could not decode text file with any supported encoding")
            
            # Count lines
            lines = text.split('\n')
            metadata.update({
                "total_lines": len(lines),
                "non_empty_lines": len([line for line in lines if line.strip()]),
                "encoding_used": metadata["encoding"]
            })
            
            return text, metadata
            
        except Exception as e:
            raise Exception(f"Failed to parse TXT: {e}")
    
    def _create_chunks(
        self,
        text: str,
        chunk_size: int,
        chunk_overlap: int,
        base_metadata: Dict[str, Any]
    ) -> List[DocumentChunk]:
        """Create overlapping chunks from text.
        
        Args:
            text: Full text to chunk
            chunk_size: Target chunk size in tokens
            chunk_overlap: Overlap between chunks in tokens
            base_metadata: Base metadata to include in all chunks
            
        Returns:
            List of DocumentChunk objects
        """
        if not text.strip():
            return []
        
        # Convert token sizes to approximate character counts (1 token ≈ 4 chars)
        chunk_chars = chunk_size * 4
        overlap_chars = chunk_overlap * 4
        
        chunks = []
        start_pos = 0
        chunk_index = 0
        
        while start_pos < len(text):
            # Calculate end position
            end_pos = min(start_pos + chunk_chars, len(text))
            
            # Try to break at sentence or paragraph boundaries
            if end_pos < len(text):
                # Look for sentence endings within the last 20% of the chunk
                search_start = max(start_pos, end_pos - chunk_chars // 5)
                sentence_end = self._find_sentence_boundary(text, search_start, end_pos)
                
                if sentence_end > start_pos:
                    end_pos = sentence_end
            
            # Extract chunk content
            chunk_content = text[start_pos:end_pos].strip()
            
            if chunk_content:
                chunk_metadata = base_metadata.copy()
                chunk_metadata.update({
                    "char_start": start_pos,
                    "char_end": end_pos,
                    "chunk_method": "sliding_window"
                })
                
                chunk = DocumentChunk(
                    content=chunk_content,
                    chunk_index=chunk_index,
                    start_position=start_pos,
                    end_position=end_pos,
                    metadata=chunk_metadata
                )
                
                chunks.append(chunk)
                chunk_index += 1
            
            # Move to next chunk with overlap
            next_start = end_pos - overlap_chars
            
            # Ensure we're making progress
            if next_start <= start_pos:
                next_start = start_pos + max(1, chunk_chars // 2)
            
            start_pos = next_start
            
            # Safety check to prevent infinite loops
            if start_pos >= len(text):
                break
        
        logger.debug(f"Created {len(chunks)} chunks from {len(text)} characters")
        return chunks
    
    def _find_sentence_boundary(self, text: str, start: int, end: int) -> int:
        """Find a good sentence boundary within the given range.
        
        Returns:
            Position of sentence boundary, or end if none found
        """
        # Look for sentence endings (., !, ?) followed by whitespace
        sentence_pattern = r'[.!?]\s+'
        
        # Search backwards from end
        for match in re.finditer(sentence_pattern, text[start:end]):
            boundary = start + match.end()
            if boundary > start and boundary < end:
                return boundary
        
        # If no sentence boundary found, look for paragraph breaks
        para_pattern = r'\n\s*\n'
        for match in re.finditer(para_pattern, text[start:end]):
            boundary = start + match.end()
            if boundary > start and boundary < end:
                return boundary
        
        # If no good boundary found, return original end
        return end
    
    def get_supported_file_types(self) -> List[str]:
        """Get list of supported file extensions."""
        return [file_type.value for file_type in FileType]
    
    def detect_file_type(self, filename: str) -> Optional[FileType]:
        """Detect file type from filename extension.
        
        Args:
            filename: Name of the file
            
        Returns:
            FileType if supported, None otherwise
        """
        extension = Path(filename).suffix.lower().lstrip('.')
        
        try:
            return FileType(extension)
        except ValueError:
            return None
    
    async def close(self) -> None:
        """Clean up resources."""
        if hasattr(self, 'executor'):
            self.executor.shutdown(wait=True)
            logger.info("Document parser shut down")
    
    def __del__(self):
        """Cleanup on deletion."""
        if hasattr(self, 'executor'):
            try:
                self.executor.shutdown(wait=False)
            except:
                pass

