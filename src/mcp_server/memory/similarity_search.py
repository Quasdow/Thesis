"""
Similarity Search
=================
Multi-strategy similarity search for finding similar past analyses.

Purpose: Solve Limitation #6 - No Learning from Past Analyses
"""

import re
from dataclasses import dataclass
from typing import Dict, List, Set, Optional
import logging

from .knowledge_graph import AnalysisMemory, AnalysisRecord

logger = logging.getLogger(__name__)


# Important keywords for weighted matching
IMPORTANT_KEYWORDS = {
    "metrics": ["revenue", "doanh thu", "sales", "orders", "customers", "products"],
    "operations": ["sum", "count", "average", "mean", "total", "top", "compare", "so sánh"],
    "dimensions": ["category", "danh mục", "product", "time", "month", "tháng", "quarter", "quý"],
    "sources": ["olist", "retail", "sql", "csv", "database"],
    "analysis_types": ["segmentation", "trend", "revenue", "growth", "forecast"],
}


@dataclass
class SimilarityMatch:
    """Result of similarity search."""
    record: AnalysisRecord
    similarity_score: float
    match_type: str  # "exact", "keyword", "type", "fuzzy"
    
    def to_dict(self) -> Dict:
        """Convert to dictionary for output."""
        return {
            "record_id": self.record.record_id,
            "original_query": self.record.query,
            "analysis_type": self.record.analysis_type,
            "similarity_score": self.similarity_score,
            "match_type": self.match_type,
            "execution_time": self.record.execution_time,
            "created_at": self.record.created_at,
            "code_preview": self.record.generated_code[:200] if self.record.generated_code else ""
        }


class SimilaritySearcher:
    """
    Multi-strategy similarity search.
    
    Strategies:
    1. Exact match (hash-based)
    2. Keyword similarity (Jaccard + weighted)
    3. Type-based matching
    4. Full-text search fallback
    """
    
    def __init__(self, memory: AnalysisMemory):
        """
        Initialize searcher.
        
        Args:
            memory: AnalysisMemory instance
        """
        self.memory = memory
        logger.info("SimilaritySearcher initialized")
    
    def find_similar(
        self,
        query: str,
        limit: int = 5,
        min_similarity: float = 0.3
    ) -> Dict:
        """
        Find similar past analyses.
        
        Args:
            query: Analysis query to search for
            limit: Maximum number of matches
            min_similarity: Minimum similarity score (0-1)
            
        Returns:
            Search result with matches and recommendations
        """
        logger.info(f"Searching for similar analyses: {query[:50]}...")
        
        matches: List[SimilarityMatch] = []
        exact_match_found = False
        
        # Strategy 1: Exact match
        exact = self.memory.search_by_hash(query)
        if exact:
            matches.append(SimilarityMatch(
                record=exact,
                similarity_score=1.0,
                match_type="exact"
            ))
            exact_match_found = True
            logger.info(f"Exact match found: {exact.record_id}")
        
        # Strategy 2: Keyword similarity
        keyword_matches = self._search_by_keywords(query, limit=limit * 2)
        for record, score in keyword_matches:
            if score >= min_similarity:
                # Avoid duplicates
                if not any(m.record.record_id == record.record_id for m in matches):
                    matches.append(SimilarityMatch(
                        record=record,
                        similarity_score=score,
                        match_type="keyword"
                    ))
        
        # Strategy 3: Type-based matching
        detected_type = self._detect_analysis_type(query)
        if detected_type:
            type_matches = self.memory.search_by_type(detected_type, limit=limit)
            for record in type_matches:
                # Calculate similarity with type boost
                score = self._calculate_type_similarity(query, record)
                if score >= min_similarity:
                    if not any(m.record.record_id == record.record_id for m in matches):
                        matches.append(SimilarityMatch(
                            record=record,
                            similarity_score=score,
                            match_type="type"
                        ))
        
        # Strategy 4: Full-text search fallback
        if len(matches) < limit:
            fts_records = self.memory.search_fulltext(query, limit=limit)
            for record in fts_records:
                if not any(m.record.record_id == record.record_id for m in matches):
                    score = self._calculate_keyword_similarity(query, record.query)
                    if score >= min_similarity:
                        matches.append(SimilarityMatch(
                            record=record,
                            similarity_score=score,
                            match_type="fuzzy"
                        ))
        
        # Sort by score and limit
        matches.sort(key=lambda m: m.similarity_score, reverse=True)
        matches = matches[:limit]
        
        # Generate recommendation
        recommendation = self._generate_recommendation(matches, exact_match_found)
        
        # Get stats
        stats = self.memory.get_stats()
        
        result = {
            "matches": [m.to_dict() for m in matches],
            "exact_match_found": exact_match_found,
            "best_match_score": matches[0].similarity_score if matches else 0,
            "recommendation": recommendation,
            "total_in_memory": stats["total_analyses"]
        }
        
        logger.info(f"Found {len(matches)} matches, best score: {result['best_match_score']:.2f}")
        
        return result
    
    def _search_by_keywords(
        self,
        query: str,
        limit: int = 10
    ) -> List[tuple]:
        """Search using keyword similarity."""
        # Get all records (or recent ones for large DBs)
        records = self.memory.get_recent(limit=100)
        
        results = []
        for record in records:
            score = self._calculate_keyword_similarity(query, record.query)
            if score > 0:
                results.append((record, score))
        
        # Sort by score
        results.sort(key=lambda x: x[1], reverse=True)
        
        return results[:limit]
    
    def _calculate_keyword_similarity(
        self,
        query1: str,
        query2: str
    ) -> float:
        """
        Calculate keyword-based similarity.
        
        Uses Jaccard similarity with weighted important keywords.
        """
        # Tokenize
        tokens1 = self._tokenize(query1)
        tokens2 = self._tokenize(query2)
        
        if not tokens1 or not tokens2:
            return 0.0
        
        # Jaccard similarity
        intersection = len(tokens1 & tokens2)
        union = len(tokens1 | tokens2)
        base_score = intersection / union if union > 0 else 0
        
        # Weighted boost for important keywords
        important_matches = 0
        total_important = 0
        
        for category, keywords in IMPORTANT_KEYWORDS.items():
            for keyword in keywords:
                if keyword in query1.lower():
                    total_important += 1
                    if keyword in query2.lower():
                        important_matches += 1
        
        # Boost score based on important keyword matches
        if total_important > 0:
            importance_boost = (important_matches / total_important) * 0.3
            base_score = min(1.0, base_score + importance_boost)
        
        return base_score
    
    def _calculate_type_similarity(
        self,
        query: str,
        record: AnalysisRecord
    ) -> float:
        """Calculate similarity with type consideration."""
        base_score = self._calculate_keyword_similarity(query, record.query)
        
        # Type match bonus
        query_type = self._detect_analysis_type(query)
        if query_type and query_type == record.analysis_type:
            # Same type: boost score
            return 0.6 + (base_score * 0.4)
        else:
            # Different type: lower score
            return base_score * 0.5
    
    def _tokenize(self, text: str) -> Set[str]:
        """Tokenize text into normalized words."""
        # Remove special characters and lowercase
        text = re.sub(r'[^\w\s]', ' ', text.lower())
        # Split and filter short words
        tokens = {w for w in text.split() if len(w) > 2}
        return tokens
    
    def _detect_analysis_type(self, query: str) -> Optional[str]:
        """Detect analysis type from query."""
        query_lower = query.lower()
        
        type_patterns = {
            "revenue_by_category": ["revenue", "category", "doanh thu", "danh mục"],
            "customer_segmentation": ["segment", "customer", "khách hàng", "phân khúc"],
            "time_series_analysis": ["time", "trend", "monthly", "xu hướng", "tháng"],
        }
        
        for analysis_type, patterns in type_patterns.items():
            if any(p in query_lower for p in patterns):
                return analysis_type
        
        return None
    
    def _generate_recommendation(
        self,
        matches: List[SimilarityMatch],
        exact_match_found: bool
    ) -> str:
        """Generate recommendation based on search results."""
        if not matches:
            return "No similar analyses found. Generate new code recommended."
        
        if exact_match_found:
            return f"Exact match found! Reuse code from '{matches[0].record.record_id}'."
        
        best_score = matches[0].similarity_score
        
        if best_score >= 0.8:
            return f"High similarity match found ({best_score:.0%}). Consider adapting existing code."
        elif best_score >= 0.5:
            return f"Moderate similarity match found ({best_score:.0%}). Review for reference."
        else:
            return f"Low similarity matches only ({best_score:.0%}). Generate new code recommended."
    
    def get_recommendations_for_query(self, query: str) -> Dict:
        """
        Get code recommendations based on similar past analyses.
        
        Args:
            query: Analysis query
            
        Returns:
            Recommendations with code snippets
        """
        result = self.find_similar(query, limit=3)
        
        recommendations = []
        for match in result["matches"]:
            if match["similarity_score"] >= 0.5:
                recommendations.append({
                    "source": match["record_id"],
                    "similarity": match["similarity_score"],
                    "original_query": match["original_query"],
                    "code_preview": match["code_preview"],
                    "adaptation_needed": match["similarity_score"] < 1.0
                })
        
        return {
            "recommendations": recommendations,
            "best_approach": result["recommendation"],
            "can_reuse": result["exact_match_found"] or result["best_match_score"] >= 0.8
        }
