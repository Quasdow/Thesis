"""
Knowledge Graph / Analysis Memory
=================================
SQLite-based storage for past analyses.

Purpose: Solve Limitation #6 - No Learning from Past Analyses
"""

import sqlite3
import hashlib
import json
from pathlib import Path
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


@dataclass
class AnalysisRecord:
    """Record of a completed analysis."""
    record_id: str
    query: str
    query_hash: str
    analysis_type: str
    generated_code: str
    execution_time: float
    created_at: str
    parameters: Dict = field(default_factory=dict)
    result_summary: Dict = field(default_factory=dict)
    tags: List[str] = field(default_factory=list)
    success: bool = True
    
    @classmethod
    def create(
        cls,
        query: str,
        analysis_type: str,
        generated_code: str,
        execution_time: float,
        parameters: Optional[Dict] = None,
        result_summary: Optional[Dict] = None,
        tags: Optional[List[str]] = None,
        success: bool = True
    ) -> "AnalysisRecord":
        """Factory method to create a new record."""
        query_hash = hashlib.md5(query.lower().strip().encode()).hexdigest()[:12]
        timestamp = datetime.now().isoformat()
        record_id = f"{query_hash}_{int(datetime.now().timestamp())}"
        
        return cls(
            record_id=record_id,
            query=query,
            query_hash=query_hash,
            analysis_type=analysis_type,
            generated_code=generated_code,
            execution_time=execution_time,
            created_at=timestamp,
            parameters=parameters or {},
            result_summary=result_summary or {},
            tags=tags or [],
            success=success
        )
    
    def to_dict(self) -> Dict:
        """Convert to dictionary."""
        return {
            "record_id": self.record_id,
            "query": self.query,
            "query_hash": self.query_hash,
            "analysis_type": self.analysis_type,
            "generated_code": self.generated_code,
            "execution_time": self.execution_time,
            "created_at": self.created_at,
            "parameters": self.parameters,
            "result_summary": self.result_summary,
            "tags": self.tags,
            "success": self.success
        }
    
    @classmethod
    def from_dict(cls, data: Dict) -> "AnalysisRecord":
        """Create from dictionary."""
        return cls(
            record_id=data["record_id"],
            query=data["query"],
            query_hash=data["query_hash"],
            analysis_type=data["analysis_type"],
            generated_code=data["generated_code"],
            execution_time=data["execution_time"],
            created_at=data["created_at"],
            parameters=data.get("parameters", {}),
            result_summary=data.get("result_summary", {}),
            tags=data.get("tags", []),
            success=data.get("success", True)
        )


class AnalysisMemory:
    """
    SQLite-based memory for past analyses.
    
    Features:
    - Store analysis records with metadata
    - Full-text search (FTS5)
    - Hash-based exact matching
    - Statistics and reporting
    """
    
    def __init__(self, db_path: Optional[Path] = None):
        """
        Initialize analysis memory.
        
        Args:
            db_path: Path to SQLite database file
        """
        if db_path is None:
            # Default path
            db_path = Path("data/artifacts/mcp/analysis_memory.db")
        
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        
        self._init_database()
        
        logger.info(f"AnalysisMemory initialized: {self.db_path}")
    
    def _init_database(self):
        """Initialize database schema."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Main analyses table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS analyses (
                record_id TEXT PRIMARY KEY,
                query TEXT NOT NULL,
                query_hash TEXT NOT NULL,
                analysis_type TEXT,
                generated_code TEXT,
                execution_time REAL,
                created_at TEXT,
                parameters TEXT,
                result_summary TEXT,
                tags TEXT,
                success INTEGER DEFAULT 1
            )
        """)
        
        # Indexes
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_query_hash 
            ON analyses(query_hash)
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_analysis_type 
            ON analyses(analysis_type)
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_created_at 
            ON analyses(created_at)
        """)
        
        # FTS5 virtual table for full-text search
        cursor.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS analyses_fts USING fts5(
                record_id,
                query,
                tags,
                content='analyses',
                content_rowid='rowid'
            )
        """)
        
        # Triggers to keep FTS in sync
        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS analyses_ai AFTER INSERT ON analyses BEGIN
                INSERT INTO analyses_fts(rowid, record_id, query, tags)
                VALUES (new.rowid, new.record_id, new.query, new.tags);
            END
        """)
        
        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS analyses_ad AFTER DELETE ON analyses BEGIN
                INSERT INTO analyses_fts(analyses_fts, rowid, record_id, query, tags)
                VALUES ('delete', old.rowid, old.record_id, old.query, old.tags);
            END
        """)
        
        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS analyses_au AFTER UPDATE ON analyses BEGIN
                INSERT INTO analyses_fts(analyses_fts, rowid, record_id, query, tags)
                VALUES ('delete', old.rowid, old.record_id, old.query, old.tags);
                INSERT INTO analyses_fts(rowid, record_id, query, tags)
                VALUES (new.rowid, new.record_id, new.query, new.tags);
            END
        """)
        
        conn.commit()
        conn.close()
        
        logger.debug("Database schema initialized")
    
    def store(self, record: AnalysisRecord) -> str:
        """
        Store an analysis record.
        
        Args:
            record: AnalysisRecord to store
            
        Returns:
            record_id of stored record
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute("""
                INSERT OR REPLACE INTO analyses 
                (record_id, query, query_hash, analysis_type, generated_code,
                 execution_time, created_at, parameters, result_summary, tags, success)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                record.record_id,
                record.query,
                record.query_hash,
                record.analysis_type,
                record.generated_code,
                record.execution_time,
                record.created_at,
                json.dumps(record.parameters),
                json.dumps(record.result_summary),
                json.dumps(record.tags),
                1 if record.success else 0
            ))
            
            conn.commit()
            logger.info(f"Stored analysis: {record.record_id}")
            
            return record.record_id
            
        except Exception as e:
            logger.error(f"Failed to store analysis: {e}")
            raise
        finally:
            conn.close()
    
    def get(self, record_id: str) -> Optional[AnalysisRecord]:
        """
        Get a record by ID.
        
        Args:
            record_id: Record ID
            
        Returns:
            AnalysisRecord or None if not found
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute("""
                SELECT record_id, query, query_hash, analysis_type, generated_code,
                       execution_time, created_at, parameters, result_summary, tags, success
                FROM analyses
                WHERE record_id = ?
            """, (record_id,))
            
            row = cursor.fetchone()
            if row:
                return self._row_to_record(row)
            return None
            
        finally:
            conn.close()
    
    def search_by_hash(self, query: str) -> Optional[AnalysisRecord]:
        """
        Find exact match by query hash.
        
        Args:
            query: Query string
            
        Returns:
            AnalysisRecord if exact match found
        """
        query_hash = hashlib.md5(query.lower().strip().encode()).hexdigest()[:12]
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute("""
                SELECT record_id, query, query_hash, analysis_type, generated_code,
                       execution_time, created_at, parameters, result_summary, tags, success
                FROM analyses
                WHERE query_hash = ?
                ORDER BY created_at DESC
                LIMIT 1
            """, (query_hash,))
            
            row = cursor.fetchone()
            if row:
                logger.info(f"Exact match found for query hash: {query_hash}")
                return self._row_to_record(row)
            return None
            
        finally:
            conn.close()
    
    def search_fulltext(self, query: str, limit: int = 10) -> List[AnalysisRecord]:
        """
        Full-text search across queries and tags.
        
        Args:
            query: Search query
            limit: Maximum results
            
        Returns:
            List of matching records
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            # Tokenize query for OR search
            tokens = query.lower().split()
            fts_query = " OR ".join(tokens)
            
            cursor.execute("""
                SELECT a.record_id, a.query, a.query_hash, a.analysis_type, 
                       a.generated_code, a.execution_time, a.created_at, 
                       a.parameters, a.result_summary, a.tags, a.success
                FROM analyses a
                INNER JOIN analyses_fts fts ON a.record_id = fts.record_id
                WHERE analyses_fts MATCH ?
                ORDER BY a.created_at DESC
                LIMIT ?
            """, (fts_query, limit))
            
            rows = cursor.fetchall()
            return [self._row_to_record(row) for row in rows]
            
        except Exception as e:
            logger.warning(f"FTS search failed, falling back to LIKE: {e}")
            # Fallback to LIKE search
            cursor.execute("""
                SELECT record_id, query, query_hash, analysis_type, generated_code,
                       execution_time, created_at, parameters, result_summary, tags, success
                FROM analyses
                WHERE query LIKE ?
                ORDER BY created_at DESC
                LIMIT ?
            """, (f"%{query}%", limit))
            
            rows = cursor.fetchall()
            return [self._row_to_record(row) for row in rows]
            
        finally:
            conn.close()
    
    def search_by_type(
        self,
        analysis_type: str,
        limit: int = 10
    ) -> List[AnalysisRecord]:
        """
        Find analyses by type.
        
        Args:
            analysis_type: Type of analysis
            limit: Maximum results
            
        Returns:
            List of matching records
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute("""
                SELECT record_id, query, query_hash, analysis_type, generated_code,
                       execution_time, created_at, parameters, result_summary, tags, success
                FROM analyses
                WHERE analysis_type = ?
                ORDER BY created_at DESC
                LIMIT ?
            """, (analysis_type, limit))
            
            rows = cursor.fetchall()
            return [self._row_to_record(row) for row in rows]
            
        finally:
            conn.close()
    
    def get_recent(self, limit: int = 10) -> List[AnalysisRecord]:
        """
        Get most recent analyses.
        
        Args:
            limit: Maximum results
            
        Returns:
            List of recent records
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute("""
                SELECT record_id, query, query_hash, analysis_type, generated_code,
                       execution_time, created_at, parameters, result_summary, tags, success
                FROM analyses
                ORDER BY created_at DESC
                LIMIT ?
            """, (limit,))
            
            rows = cursor.fetchall()
            return [self._row_to_record(row) for row in rows]
            
        finally:
            conn.close()
    
    def get_stats(self) -> Dict:
        """
        Get memory statistics.
        
        Returns:
            Statistics dictionary
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            # Total count
            cursor.execute("SELECT COUNT(*) FROM analyses")
            total = cursor.fetchone()[0]
            
            # By type
            cursor.execute("""
                SELECT analysis_type, COUNT(*) 
                FROM analyses 
                GROUP BY analysis_type
            """)
            by_type = dict(cursor.fetchall())
            
            # Average execution time
            cursor.execute("SELECT AVG(execution_time) FROM analyses")
            avg_time = cursor.fetchone()[0] or 0
            
            # Success rate
            cursor.execute("SELECT AVG(success) FROM analyses")
            success_rate = cursor.fetchone()[0] or 0
            
            return {
                "total_analyses": total,
                "by_type": by_type,
                "average_execution_time": avg_time,
                "success_rate": success_rate
            }
            
        finally:
            conn.close()
    
    def _row_to_record(self, row: tuple) -> AnalysisRecord:
        """Convert database row to AnalysisRecord."""
        return AnalysisRecord(
            record_id=row[0],
            query=row[1],
            query_hash=row[2],
            analysis_type=row[3],
            generated_code=row[4],
            execution_time=row[5],
            created_at=row[6],
            parameters=json.loads(row[7]) if row[7] else {},
            result_summary=json.loads(row[8]) if row[8] else {},
            tags=json.loads(row[9]) if row[9] else [],
            success=bool(row[10])
        )
    
    def delete(self, record_id: str) -> bool:
        """Delete a record by ID."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute("DELETE FROM analyses WHERE record_id = ?", (record_id,))
            conn.commit()
            return cursor.rowcount > 0
        finally:
            conn.close()
    
    def clear(self):
        """Clear all records."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute("DELETE FROM analyses")
            conn.commit()
            logger.info("Memory cleared")
        finally:
            conn.close()
