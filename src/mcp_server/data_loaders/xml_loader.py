"""
XML Data Loader
===============
Loader for XML files.

Uses pandas read_xml (requires lxml) or ElementTree fallback.
"""

import pandas as pd
import time
import logging
from pathlib import Path
from typing import Dict, Any, Optional, Union, List
import xml.etree.ElementTree as ET

from .base import BaseDataLoader, LoadResult, SchemaInfo

logger = logging.getLogger(__name__)


class XMLLoader(BaseDataLoader):
    """
    Loader for XML files.
    
    Features:
    - XPath support for record selection
    - Attribute and element extraction
    - Namespace handling
    - Nested structure flattening
    """
    
    SUPPORTED_EXTENSIONS = ['.xml', '.xsd']
    FORMAT_NAME = "XML"
    
    # Default options
    DEFAULT_OPTIONS = {
        "xpath": None,  # XPath to records (e.g., ".//item")
        "namespaces": None,  # Dict of namespace prefixes
        "encoding": "utf-8",
        "parser": "auto",  # auto, lxml, etree
        "attrs_only": False,  # Only extract attributes
        "elems_only": False,  # Only extract elements
    }
    
    def __init__(self, options: Optional[Dict[str, Any]] = None):
        """Initialize XML loader."""
        super().__init__(options)
        self.options = {**self.DEFAULT_OPTIONS, **(options or {})}
        self._check_dependencies()
    
    def _check_dependencies(self):
        """Check if lxml is available."""
        try:
            import lxml
            self._has_lxml = True
        except ImportError:
            self._has_lxml = False
            logger.info("lxml not installed. Using ElementTree (limited features).")
    
    def load(self, file_path: Union[str, Path], **kwargs) -> LoadResult:
        """
        Load XML file into DataFrame.
        
        Args:
            file_path: Path to XML file
            **kwargs: Override options
                - xpath: XPath expression to select records
                - namespaces: Dict of namespace prefixes
                - parser: 'lxml' or 'etree'
            
        Returns:
            LoadResult with DataFrame and metadata
        """
        start_time = time.time()
        path = Path(file_path)
        
        # Validate file
        is_valid, error = self.validate_file(path)
        if not is_valid:
            return LoadResult(
                success=False,
                error=error,
                load_time_seconds=time.time() - start_time
            )
        
        # Merge options
        load_options = {**self.options, **kwargs}
        
        try:
            logger.info(f"Loading XML: {path.name}")
            
            # Determine parser
            parser = load_options.get("parser", "auto")
            if parser == "auto":
                parser = "lxml" if self._has_lxml else "etree"
            
            # Try pandas read_xml first (requires lxml or etree)
            xpath = load_options.get("xpath")
            
            if parser == "lxml" and self._has_lxml:
                df = self._load_with_pandas(path, xpath, load_options)
            else:
                df = self._load_with_etree(path, xpath, load_options)
            
            load_time = time.time() - start_time
            
            # Extract schema
            schema_info = self.extract_schema(df, path)
            
            metadata = {
                "loader": self.FORMAT_NAME,
                "parser": parser,
                "xpath": xpath,
                "options_used": load_options
            }
            
            logger.info(f"  [OK] Loaded {len(df):,} rows, {len(df.columns)} columns in {load_time:.2f}s")
            
            return LoadResult(
                success=True,
                dataframe=df,
                schema=schema_info.to_dict(),
                metadata=metadata,
                load_time_seconds=load_time
            )
            
        except Exception as e:
            logger.error(f"  [X] XML load failed: {e}")
            return LoadResult(
                success=False,
                error=str(e),
                load_time_seconds=time.time() - start_time
            )
    
    def extract_schema(self, df: pd.DataFrame, file_path: Union[str, Path]) -> SchemaInfo:
        """Extract schema from loaded DataFrame."""
        path = Path(file_path)
        
        return SchemaInfo(
            columns=self.extract_column_info(df),
            row_count=len(df),
            file_path=str(path.absolute()),
            file_format=self.FORMAT_NAME,
            file_size_bytes=self.get_file_size(path),
            checksum=self.compute_checksum(path),
            loaded_at=pd.Timestamp.now().isoformat(),
            sample_values=self.get_sample_values(df)
        )
    
    def _load_with_pandas(
        self,
        file_path: Path,
        xpath: Optional[str],
        options: Dict[str, Any]
    ) -> pd.DataFrame:
        """
        Load XML using pandas read_xml.
        
        Requires lxml for full XPath support.
        """
        read_args = {
            "path_or_buffer": file_path,
            "parser": "lxml"
        }
        
        if xpath:
            read_args["xpath"] = xpath
        
        if options.get("namespaces"):
            read_args["namespaces"] = options["namespaces"]
        
        if options.get("attrs_only"):
            read_args["attrs_only"] = True
        elif options.get("elems_only"):
            read_args["elems_only"] = True
        
        return pd.read_xml(**read_args)
    
    def _load_with_etree(
        self,
        file_path: Path,
        xpath: Optional[str],
        options: Dict[str, Any]
    ) -> pd.DataFrame:
        """
        Load XML using ElementTree (fallback).
        
        More limited but doesn't require lxml.
        """
        tree = ET.parse(file_path)
        root = tree.getroot()
        
        # Find records
        if xpath:
            # ElementTree has limited XPath support
            records = root.findall(xpath)
        else:
            # Try to auto-detect records (first level children)
            records = list(root)
        
        if not records:
            # Maybe root is the only record
            records = [root]
        
        # Extract data from records
        data = []
        for record in records:
            row = {}
            
            # Add attributes
            if not options.get("elems_only"):
                for key, value in record.attrib.items():
                    row[f"@{key}"] = value
            
            # Add elements
            if not options.get("attrs_only"):
                for child in record:
                    # Remove namespace from tag
                    tag = child.tag.split('}')[-1] if '}' in child.tag else child.tag
                    
                    # Handle text content
                    if child.text and child.text.strip():
                        row[tag] = child.text.strip()
                    
                    # Handle attributes of child
                    for key, value in child.attrib.items():
                        row[f"{tag}/@{key}"] = value
                    
                    # Handle nested children (flatten one level)
                    for subchild in child:
                        subtag = subchild.tag.split('}')[-1] if '}' in subchild.tag else subchild.tag
                        if subchild.text and subchild.text.strip():
                            row[f"{tag}/{subtag}"] = subchild.text.strip()
            
            data.append(row)
        
        return pd.DataFrame(data)
    
    def preview_structure(self, file_path: Union[str, Path], max_depth: int = 3) -> Dict[str, Any]:
        """
        Preview XML structure without full loading.
        
        Args:
            file_path: Path to XML file
            max_depth: Maximum depth to analyze
            
        Returns:
            Structure analysis
        """
        path = Path(file_path)
        
        try:
            tree = ET.parse(path)
            root = tree.getroot()
            
            def analyze_element(elem, depth: int = 0) -> Dict:
                if depth > max_depth:
                    return {"tag": "...", "truncated": True}
                
                result = {
                    "tag": elem.tag.split('}')[-1] if '}' in elem.tag else elem.tag,
                    "attributes": dict(elem.attrib) if elem.attrib else None,
                    "text": elem.text.strip()[:100] if elem.text and elem.text.strip() else None,
                    "children_count": len(list(elem))
                }
                
                if depth < max_depth and len(list(elem)) > 0:
                    # Get unique child tags
                    child_tags = {}
                    for child in elem:
                        tag = child.tag.split('}')[-1] if '}' in child.tag else child.tag
                        if tag not in child_tags:
                            child_tags[tag] = analyze_element(child, depth + 1)
                    result["children_sample"] = child_tags
                
                return result
            
            # Count total elements
            total_elements = sum(1 for _ in root.iter())
            
            return {
                "file": str(path),
                "root": analyze_element(root),
                "total_elements": total_elements,
                "namespaces": self._extract_namespaces(root)
            }
            
        except Exception as e:
            return {"error": str(e)}
    
    def _extract_namespaces(self, root: ET.Element) -> Dict[str, str]:
        """Extract namespace declarations from root element."""
        namespaces = {}
        
        for key, value in root.attrib.items():
            if key.startswith('{') or key.startswith('xmlns'):
                prefix = key.split(':')[-1] if ':' in key else 'default'
                namespaces[prefix] = value
        
        return namespaces
    
    def suggest_xpath(self, file_path: Union[str, Path]) -> List[str]:
        """
        Suggest XPath expressions for data extraction.
        
        Args:
            file_path: Path to XML file
            
        Returns:
            List of suggested XPath expressions
        """
        path = Path(file_path)
        suggestions = []
        
        try:
            tree = ET.parse(path)
            root = tree.getroot()
            
            # Get unique child tag names
            child_tags = set()
            for child in root:
                tag = child.tag.split('}')[-1] if '}' in child.tag else child.tag
                child_tags.add(tag)
            
            # Suggest based on structure
            for tag in child_tags:
                suggestions.append(f".//{tag}")
                suggestions.append(f"./{tag}")
            
            # If children have common structure, suggest deeper paths
            if len(child_tags) == 1:
                tag = list(child_tags)[0]
                first_child = root.find(f".//{tag}")
                if first_child is not None:
                    for grandchild in first_child:
                        gtag = grandchild.tag.split('}')[-1] if '}' in grandchild.tag else grandchild.tag
                        suggestions.append(f".//{tag}/{gtag}")
            
        except Exception as e:
            suggestions.append(f"# Error analyzing: {e}")
        
        return suggestions