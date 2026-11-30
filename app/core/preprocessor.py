"""
Code preprocessing module for cleaning and formatting code before analysis
"""

import re
import ast
import json
from typing import Dict, List, Any, Optional, Tuple
from pathlib import Path
import hashlib
from app.core.logging import get_logger

logger = get_logger(__name__)


class CodePreprocessor:
    """Preprocesses code for AI analysis"""
    
    def __init__(self):
        self.supported_languages = {
            '.js': 'javascript',
            '.ts': 'typescript',
            '.py': 'python',
            '.dockerfile': 'docker',
            '.yml': 'yaml',
            '.yaml': 'yaml',
            '.json': 'json',
            '.jsx': 'javascript',
            '.tsx': 'typescript',
            '.vue': 'vue',
            '.java': 'java',
            '.go': 'go',
            '.rs': 'rust',
            '.php': 'php',
            '.rb': 'ruby'
        }
    
    def preprocess_code(self, code_content: str, file_path: Optional[str] = None, language: Optional[str] = None) -> Dict[str, Any]:
        """Main preprocessing function"""
        try:
            # Detect language if not provided
            if not language and file_path:
                language = self._detect_language(file_path)
            elif not language:
                language = self._detect_language_from_content(code_content)
            
            # Clean and format code
            cleaned_code = self._clean_code(code_content, language)
            
            # Extract metadata
            metadata = self._extract_metadata(cleaned_code, language, file_path)
            
            # Generate code hash
            code_hash = self._generate_hash(cleaned_code)
            
            # Tokenize code
            tokens = self._tokenize_code(cleaned_code, language)
            
            return {
                "original_code": code_content,
                "cleaned_code": cleaned_code,
                "language": language,
                "metadata": metadata,
                "code_hash": code_hash,
                "tokens": tokens,
                "preprocessing_status": "success"
            }
            
        except Exception as e:
            logger.error(f"Code preprocessing failed: {e}")
            return {
                "original_code": code_content,
                "cleaned_code": code_content,
                "language": language or "unknown",
                "metadata": {},
                "code_hash": "",
                "tokens": [],
                "preprocessing_status": "failed",
                "error": str(e)
            }
    
    def _detect_language(self, file_path: str) -> str:
        """Detect programming language from file extension"""
        file_ext = Path(file_path).suffix.lower()
        return self.supported_languages.get(file_ext, "unknown")
    
    def _detect_language_from_content(self, code_content: str) -> str:
        """Detect programming language from code content"""
        # Simple heuristics for language detection
        if re.search(r'function\s+\w+\s*\(', code_content):
            if re.search(r'const\s+|let\s+|var\s+', code_content):
                return "javascript"
            elif re.search(r'def\s+\w+\s*\(', code_content):
                return "python"
            elif re.search(r'func\s+\w+\s*\(', code_content):
                return "go"
        
        if re.search(r'FROM\s+', code_content, re.IGNORECASE):
            return "docker"
        
        if re.search(r'apiVersion:', code_content):
            return "yaml"
        
        if re.search(r'\{.*\}', code_content) and re.search(r'\[.*\]', code_content):
            return "json"
        
        return "unknown"
    
    def _clean_code(self, code_content: str, language: str) -> str:
        """Clean and format code content"""
        # Remove excessive whitespace
        cleaned = re.sub(r'\n\s*\n\s*\n', '\n\n', code_content)
        
        # Remove trailing whitespace
        cleaned = re.sub(r'[ \t]+$', '', cleaned, flags=re.MULTILINE)
        
        # Normalize line endings
        cleaned = cleaned.replace('\r\n', '\n').replace('\r', '\n')
        
        # Language-specific cleaning
        if language in ["javascript", "typescript", "python"]:
            # Remove comments (but keep docstrings for Python)
            if language == "python":
                # Remove single-line comments but keep docstrings
                cleaned = re.sub(r'#.*$', '', cleaned, flags=re.MULTILINE)
            else:
                # Remove JavaScript/TypeScript comments
                cleaned = re.sub(r'//.*$', '', cleaned, flags=re.MULTILINE)
                cleaned = re.sub(r'/\*.*?\*/', '', cleaned, flags=re.DOTALL)
        
        elif language == "docker":
            # Remove Docker comments
            cleaned = re.sub(r'#.*$', '', cleaned, flags=re.MULTILINE)
        
        # Remove empty lines at the beginning and end
        cleaned = cleaned.strip()
        
        return cleaned
    
    def _extract_metadata(self, code_content: str, language: str, file_path: Optional[str] = None) -> Dict[str, Any]:
        """Extract metadata from code"""
        metadata = {
            "lines_of_code": len(code_content.split('\n')),
            "characters": len(code_content),
            "language": language,
            "file_path": file_path
        }
        
        # Language-specific metadata extraction
        if language == "python":
            metadata.update(self._extract_python_metadata(code_content))
        elif language in ["javascript", "typescript"]:
            metadata.update(self._extract_js_metadata(code_content))
        elif language == "docker":
            metadata.update(self._extract_docker_metadata(code_content))
        elif language == "yaml":
            metadata.update(self._extract_yaml_metadata(code_content))
        elif language == "json":
            metadata.update(self._extract_json_metadata(code_content))
        
        return metadata
    
    def _extract_python_metadata(self, code_content: str) -> Dict[str, Any]:
        """Extract Python-specific metadata"""
        try:
            tree = ast.parse(code_content)
            
            functions = [node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)]
            classes = [node.name for node in ast.walk(tree) if isinstance(node, ast.ClassDef)]
            imports = [alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names]
            from_imports = [f"{node.module}.{name.name}" for node in ast.walk(tree) 
                           if isinstance(node, ast.ImportFrom) for name in node.names]
            
            return {
                "functions": functions,
                "classes": classes,
                "imports": imports + from_imports,
                "has_main": any(isinstance(node, ast.If) and 
                               isinstance(node.test, ast.Compare) and
                               any(isinstance(comp, ast.Name) and comp.id == '__name__' 
                                   for comp in node.test.ops) for node in ast.walk(tree))
            }
        except SyntaxError:
            return {"functions": [], "classes": [], "imports": [], "has_main": False}
    
    def _extract_js_metadata(self, code_content: str) -> Dict[str, Any]:
        """Extract JavaScript/TypeScript-specific metadata"""
        functions = re.findall(r'function\s+(\w+)|(\w+)\s*[:=]\s*(?:async\s+)?function|(\w+)\s*[:=]\s*(?:async\s+)?\(', code_content)
        classes = re.findall(r'class\s+(\w+)', code_content)
        imports = re.findall(r'import\s+(?:.*?from\s+)?[\'"]([^\'"]+)[\'"]', code_content)
        requires = re.findall(r'require\s*\([\'"]([^\'"]+)[\'"]', code_content)
        
        # Flatten function names
        function_names = []
        for func_match in functions:
            function_names.extend([name for name in func_match if name])
        
        return {
            "functions": function_names,
            "classes": classes,
            "imports": imports + requires
        }
    
    def _extract_docker_metadata(self, code_content: str) -> Dict[str, Any]:
        """Extract Docker-specific metadata"""
        base_images = re.findall(r'FROM\s+([^\s\n]+)', code_content, re.IGNORECASE)
        ports = re.findall(r'EXPOSE\s+(\d+)', code_content, re.IGNORECASE)
        volumes = re.findall(r'VOLUME\s+([^\n]+)', code_content, re.IGNORECASE)
        env_vars = re.findall(r'ENV\s+([^\n]+)', code_content, re.IGNORECASE)
        
        return {
            "base_images": base_images,
            "ports": ports,
            "volumes": volumes,
            "environment_variables": env_vars
        }
    
    def _extract_yaml_metadata(self, code_content: str) -> Dict[str, Any]:
        """Extract YAML-specific metadata"""
        try:
            import yaml
            yaml_data = yaml.safe_load(code_content)
            
            if isinstance(yaml_data, dict):
                return {
                    "top_level_keys": list(yaml_data.keys()),
                    "has_api_version": "apiVersion" in yaml_data,
                    "has_kind": "kind" in yaml_data,
                    "yaml_structure": "valid"
                }
        except:
            pass
        
        return {"yaml_structure": "invalid"}
    
    def _extract_json_metadata(self, code_content: str) -> Dict[str, Any]:
        """Extract JSON-specific metadata"""
        try:
            json_data = json.loads(code_content)
            
            if isinstance(json_data, dict):
                return {
                    "top_level_keys": list(json_data.keys()),
                    "json_structure": "valid"
                }
            elif isinstance(json_data, list):
                return {
                    "array_length": len(json_data),
                    "json_structure": "valid"
                }
        except:
            pass
        
        return {"json_structure": "invalid"}
    
    def _generate_hash(self, code_content: str) -> str:
        """Generate hash for code content"""
        return hashlib.sha256(code_content.encode('utf-8')).hexdigest()
    
    def _tokenize_code(self, code_content: str, language: str) -> List[str]:
        """Tokenize code into meaningful units"""
        # Simple tokenization - split on common delimiters
        tokens = re.split(r'[\s\n\t{}()\[\],;:+\-*/=<>!&|^~%]+', code_content)
        
        # Filter out empty tokens and common words
        common_words = {'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'by'}
        tokens = [token for token in tokens if token and token.lower() not in common_words and len(token) > 1]
        
        return tokens[:1000]  # Limit tokens to prevent memory issues
    
    def validate_code(self, code_content: str, language: str) -> Dict[str, Any]:
        """Validate code for common issues"""
        validation_result = {
            "is_valid": True,
            "issues": [],
            "warnings": []
        }
        
        # Check for common security issues
        security_patterns = {
            "javascript": [
                r'eval\s*\(',
                r'innerHTML\s*=',
                r'document\.write\s*\(',
                r'setTimeout\s*\([^,]+,\s*[^)]*\)',
            ],
            "python": [
                r'eval\s*\(',
                r'exec\s*\(',
                r'__import__\s*\(',
                r'input\s*\(',
            ]
        }
        
        if language in security_patterns:
            for pattern in security_patterns[language]:
                matches = re.findall(pattern, code_content, re.IGNORECASE)
                if matches:
                    validation_result["issues"].append(f"Security risk: {pattern}")
                    validation_result["is_valid"] = False
        
        # Check for basic syntax issues
        if language == "python":
            try:
                ast.parse(code_content)
            except SyntaxError as e:
                validation_result["issues"].append(f"Syntax error: {e}")
                validation_result["is_valid"] = False
        
        # Check for file size
        if len(code_content) > 100000:  # 100KB limit
            validation_result["warnings"].append("File size is large, may impact analysis performance")
        
        return validation_result


# Global preprocessor instance
code_preprocessor = CodePreprocessor()
