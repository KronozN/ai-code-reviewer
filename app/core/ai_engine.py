"""
AI Engine for code review and analysis
"""

import asyncio
from typing import Dict, List, Any, Optional
import json
import re
from transformers import AutoTokenizer, AutoModelForCausalLM
import torch
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class AIEngine:
    """AI engine for code review and analysis"""
    
    def __init__(self):
        self.tokenizer = None
        self.model = None
        self.is_initialized = False
        self._init_failed = False
        
    async def initialize(self):
        """Initialize the AI model and tokenizer"""
        try:
            logger.info(f"Initializing AI model: {settings.LLM_MODEL_NAME}")
            
            # Load tokenizer and model
            self.tokenizer = AutoTokenizer.from_pretrained(settings.LLM_MODEL_NAME)

            # Use float16 on GPU/MPS to reduce memory; float32 on CPU
            use_accelerator = torch.cuda.is_available() or torch.backends.mps.is_available()
            dtype = torch.float16 if use_accelerator else torch.float32
            self.model = AutoModelForCausalLM.from_pretrained(
                settings.LLM_MODEL_NAME, torch_dtype=dtype
            )

            # Set model to evaluation mode
            self.model.eval()

            # Move to accelerator if available
            if torch.cuda.is_available():
                self.device = "cuda"
            elif torch.backends.mps.is_available():
                self.device = "mps"
            else:
                self.device = "cpu"
            self.model = self.model.to(self.device)
            logger.info(f"Model loaded on {self.device} with dtype {dtype}")
            
            self.is_initialized = True
            logger.info("AI model initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize AI model: {e}")
            self._init_failed = True
            raise
    
    async def analyze_code(self, code_content: str, language: str, project_context: str = "") -> Dict[str, Any]:
        """Analyze code and generate review feedback"""
        if not self.is_initialized and not self._init_failed:
            try:
                await self.initialize()
            except Exception:
                return self._get_fallback_analysis()
        if not self.is_initialized:
            return self._get_fallback_analysis()
        
        try:
            # Prepare prompt for code analysis
            prompt = self._create_analysis_prompt(code_content, language, project_context)
            
            # Generate analysis
            analysis = await self._generate_analysis(prompt)
            
            # Parse and structure the analysis
            structured_analysis = self._parse_analysis(analysis, language)
            
            return structured_analysis
            
        except Exception as e:
            logger.error(f"Code analysis failed: {e}")
            return self._get_fallback_analysis()
    
    async def suggest_api_versions(self, code_content: str, language: str) -> List[Dict[str, Any]]:
        """Suggest API versions and improvements"""
        if not self.is_initialized and not self._init_failed:
            try:
                await self.initialize()
            except Exception:
                return []
        if not self.is_initialized:
            return []
        
        try:
            # Extract API information from code
            api_info = self._extract_api_info(code_content, language)
            
            # Generate suggestions
            suggestions = await self._generate_api_suggestions(api_info, language)
            
            return suggestions
            
        except Exception as e:
            logger.error(f"API suggestion generation failed: {e}")
            return []
    
    def _create_analysis_prompt(self, code_content: str, language: str, project_context: str) -> str:
        """Create a prompt for code analysis"""
        prompt = f"""
        You are an expert code reviewer specializing in {language} code and API connections.
        
        Project Context: {project_context}
        Language: {language}
        
        Please review the following code and provide:
        1. Overall quality score (0-100)
        2. Security issues found
        3. Performance issues found
        4. API-related issues found
        5. Code quality issues found
        6. Specific recommendations for improvement
        7. Whether human review is required (true/false)
        8. Priority level (low/medium/high/critical)
        
        Code to review:
        ```{language}
        {code_content}
        ```
        
        Provide your analysis in JSON format.
        """
        return prompt
    
    async def _generate_analysis(self, prompt: str) -> str:
        """Generate analysis using the AI model"""
        try:
            # Build input, using the chat template for instruct models
            if getattr(self.tokenizer, "chat_template", None):
                text = self.tokenizer.apply_chat_template(
                    [{"role": "user", "content": prompt}],
                    tokenize=False,
                    add_generation_prompt=True,
                )
                inputs = self.tokenizer(
                    text, return_tensors="pt", max_length=4096, truncation=True
                )
            else:
                inputs = self.tokenizer.encode(prompt, return_tensors="pt", max_length=512, truncation=True)
            
            # Move inputs to the model's device
            device = getattr(self, "device", "cpu")
            inputs = inputs.to(device)
            
            # Generate response
            generate_kwargs = {
                "max_new_tokens": settings.LLM_MAX_LENGTH,
                "temperature": settings.LLM_TEMPERATURE,
                "top_p": settings.LLM_TOP_P,
                "do_sample": True,
                "pad_token_id": self.tokenizer.eos_token_id,
            }
            if "attention_mask" in inputs:
                generate_kwargs["attention_mask"] = inputs["attention_mask"]
            with torch.no_grad():
                outputs = self.model.generate(inputs.input_ids, **generate_kwargs)
            
            # Decode only the generated tokens
            input_length = inputs.input_ids.shape[-1]
            generated_ids = outputs[0][input_length:]
            response = self.tokenizer.decode(generated_ids, skip_special_tokens=True)

            return response.strip()
            
        except Exception as e:
            logger.error(f"Analysis generation failed: {e}")
            raise
    
    def _parse_analysis(self, analysis: str, language: str) -> Dict[str, Any]:
        """Parse the AI-generated analysis into structured format"""
        try:
            # Try to extract JSON from the response
            json_match = re.search(r'\{.*\}', analysis, re.DOTALL)
            if json_match:
                parsed = json.loads(json_match.group())
                return self._normalize_analysis(parsed)

            # Fallback parsing if JSON extraction fails
            return self._fallback_parsing(analysis, language)
            
        except Exception as e:
            logger.error(f"Analysis parsing failed: {e}")
            return self._get_fallback_analysis()
    
    def _normalize_analysis(self, parsed: Dict[str, Any]) -> Dict[str, Any]:
        """Normalize model output to the schema expected downstream"""
        if "score" in parsed or "issues" in parsed:
            return parsed

        issues: List[str] = []
        for key in (
            "security_issues_found",
            "performance_issues_found",
            "api_related_issues_found",
            "code_quality_issues_found",
        ):
            value = parsed.get(key)
            if isinstance(value, list):
                issues.extend(str(i) for i in value)
            elif isinstance(value, str) and value:
                issues.append(value)

        score = parsed.get("overall_quality_score") or parsed.get("overall_score") or parsed.get("score")
        return {
            "score": int(score) if score is not None else 50,
            "issues": issues,
            "suggestions": [
                str(s) for s in parsed.get("specific_recommendations_for_improvement", [])
            ] if isinstance(parsed.get("specific_recommendations_for_improvement"), list) else [],
            "human_review_required": bool(
                parsed.get("whether_human_review_is_required", parsed.get("human_review_required", False))
            ),
            "priority": parsed.get("priority_level") or parsed.get("priority") or "medium",
        }

    def _fallback_parsing(self, analysis: str, language: str) -> Dict[str, Any]:
        """Fallback parsing for non-JSON responses"""
        # Extract score if present
        score_match = re.search(r'score[:\s]*(\d+)', analysis, re.IGNORECASE)
        score = int(score_match.group(1)) if score_match else 70
        
        # Extract issues
        issues = []
        if "security" in analysis.lower():
            issues.append("Security review recommended")
        if "performance" in analysis.lower():
            issues.append("Performance optimization needed")
        if "api" in analysis.lower():
            issues.append("API integration review required")
        
        return {
            "score": score,
            "issues": issues,
            "suggestions": ["Review code manually for detailed feedback"],
            "human_review_required": score < 80,
            "priority": "medium" if score < 70 else "low"
        }
    
    def _get_fallback_analysis(self) -> Dict[str, Any]:
        """Get fallback analysis when AI analysis fails"""
        return {
            "score": 50,
            "issues": ["AI analysis unavailable"],
            "suggestions": ["Manual code review required"],
            "human_review_required": True,
            "priority": "high"
        }
    
    def _extract_api_info(self, code_content: str, language: str) -> Dict[str, Any]:
        """Extract API-related information from code"""
        api_info = {
            "apis_detected": [],
            "versions_found": [],
            "endpoints_used": [],
            "authentication_methods": []
        }
        
        # Extract API calls based on language
        if language.lower() in ["javascript", "nodejs", "js"]:
            # Look for common API patterns in JavaScript
            api_patterns = [
                r'axios\.(get|post|put|delete)\([\'"]([^\'"]+)[\'"]',
                r'fetch\([\'"]([^\'"]+)[\'"]',
                r'\.api\.([a-zA-Z]+)',
                r'api\.([a-zA-Z]+)\.com',
            ]
            
            for pattern in api_patterns:
                matches = re.findall(pattern, code_content, re.IGNORECASE)
                for match in matches:
                    if isinstance(match, tuple):
                        api_info["endpoints_used"].extend(match)
                    else:
                        api_info["endpoints_used"].append(match)
        
        elif language.lower() in ["python", "py"]:
            # Look for common API patterns in Python
            api_patterns = [
                r'requests\.(get|post|put|delete)\([\'"]([^\'"]+)[\'"]',
                r'urllib\.request\.urlopen\([\'"]([^\'"]+)[\'"]',
                r'\.api\.([a-zA-Z]+)',
                r'api\.([a-zA-Z]+)\.com',
            ]
            
            for pattern in api_patterns:
                matches = re.findall(pattern, code_content, re.IGNORECASE)
                for match in matches:
                    if isinstance(match, tuple):
                        api_info["endpoints_used"].extend(match)
                    else:
                        api_info["endpoints_used"].append(match)
        
        return api_info
    
    async def _generate_api_suggestions(self, api_info: Dict[str, Any], language: str) -> List[Dict[str, Any]]:
        """Generate API version suggestions"""
        suggestions = []
        
        # This would typically involve:
        # 1. Checking current API versions
        # 2. Comparing with latest available versions
        # 3. Analyzing breaking changes
        # 4. Generating migration recommendations
        
        # For now, return a basic suggestion structure
        for endpoint in api_info.get("endpoints_used", []):
            if endpoint:
                suggestions.append({
                    "api_name": endpoint,
                    "current_version": "unknown",
                    "recommended_version": "latest",
                    "confidence_score": 0.8,
                    "reasoning": f"API {endpoint} detected in {language} code",
                    "documentation_url": f"https://api.{endpoint}.com/docs",
                    "migration_guide": f"https://api.{endpoint}.com/migration",
                    "breaking_changes": [],
                    "benefits": ["Latest security patches", "Performance improvements"]
                })
        
        return suggestions


# Global AI engine instance
ai_engine = AIEngine()
