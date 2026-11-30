"""
Feedback generator for creating detailed code review comments
"""

import json
from typing import Dict, List, Any, Optional
from datetime import datetime
from app.core.logging import get_logger

logger = get_logger(__name__)


class FeedbackGenerator:
    """Generates detailed feedback for code reviews"""
    
    def __init__(self):
        self.feedback_templates = self._load_feedback_templates()
        self.severity_levels = ["low", "medium", "high", "critical"]
        self.category_weights = {
            "security": 0.3,
            "performance": 0.2,
            "code_quality": 0.2,
            "api_integration": 0.2,
            "documentation": 0.1
        }
    
    def generate_feedback(self, ai_analysis: Dict[str, Any], preprocessed_data: Dict[str, Any]) -> Dict[str, Any]:
        """Generate comprehensive feedback from AI analysis"""
        try:
            # Generate structured feedback
            structured_feedback = self._create_structured_feedback(ai_analysis, preprocessed_data)
            
            # Generate actionable recommendations
            recommendations = self._generate_recommendations(ai_analysis, preprocessed_data)
            
            # Calculate priority score
            priority_score = self._calculate_priority_score(structured_feedback)
            
            # Determine if human review is needed
            human_review_required = self._determine_human_review(structured_feedback)
            
            # Generate summary
            summary = self._generate_summary(structured_feedback, priority_score)
            
            return {
                "feedback": structured_feedback,
                "recommendations": recommendations,
                "priority_score": priority_score,
                "human_review_required": human_review_required,
                "summary": summary,
                "generated_at": datetime.utcnow().isoformat(),
                "metadata": {
                    "language": preprocessed_data.get("language", "unknown"),
                    "file_path": preprocessed_data.get("metadata", {}).get("file_path"),
                    "lines_of_code": preprocessed_data.get("metadata", {}).get("lines_of_code", 0)
                }
            }
            
        except Exception as e:
            logger.error(f"Feedback generation failed: {e}")
            return self._get_fallback_feedback()
    
    def _create_structured_feedback(self, ai_analysis: Dict[str, Any], preprocessed_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create structured feedback from AI analysis"""
        feedback = {
            "overall_score": ai_analysis.get("score", 50),
            "categories": {},
            "issues": [],
            "strengths": [],
            "suggestions": []
        }
        
        # Process AI analysis results
        if "issues" in ai_analysis:
            feedback["issues"] = self._categorize_issues(ai_analysis["issues"])
        
        if "suggestions" in ai_analysis:
            feedback["suggestions"] = self._prioritize_suggestions(ai_analysis["suggestions"])
        
        # Add strengths based on code quality
        feedback["strengths"] = self._identify_strengths(ai_analysis, preprocessed_data)
        
        # Categorize feedback
        feedback["categories"] = self._categorize_feedback(feedback)
        
        return feedback
    
    def _categorize_issues(self, issues: List[str]) -> List[Dict[str, Any]]:
        """Categorize issues by type and severity"""
        categorized_issues = []
        
        for issue in issues:
            issue_info = {
                "description": issue,
                "category": self._classify_issue_category(issue),
                "severity": self._classify_issue_severity(issue),
                "line_number": None,  # Would be populated by more advanced analysis
                "suggestion": self._get_issue_suggestion(issue)
            }
            categorized_issues.append(issue_info)
        
        return categorized_issues
    
    def _classify_issue_category(self, issue: str) -> str:
        """Classify issue into a category"""
        issue_lower = issue.lower()
        
        if any(word in issue_lower for word in ["security", "vulnerability", "auth", "permission"]):
            return "security"
        elif any(word in issue_lower for word in ["performance", "efficiency", "optimization", "memory", "cpu"]):
            return "performance"
        elif any(word in issue_lower for word in ["api", "endpoint", "version", "deprecated"]):
            return "api_integration"
        elif any(word in issue_lower for word in ["documentation", "comment", "readme"]):
            return "documentation"
        else:
            return "code_quality"
    
    def _classify_issue_severity(self, issue: str) -> str:
        """Classify issue severity"""
        issue_lower = issue.lower()
        
        if any(word in issue_lower for word in ["critical", "security", "vulnerability", "crash", "error"]):
            return "critical"
        elif any(word in issue_lower for word in ["high", "important", "major", "performance"]):
            return "high"
        elif any(word in issue_lower for word in ["medium", "moderate", "warning"]):
            return "medium"
        else:
            return "low"
    
    def _get_issue_suggestion(self, issue: str) -> str:
        """Get suggestion for fixing an issue"""
        issue_lower = issue.lower()
        
        if "security" in issue_lower:
            return "Review security implications and implement proper validation"
        elif "performance" in issue_lower:
            return "Consider optimization techniques and caching strategies"
        elif "api" in issue_lower:
            return "Check API documentation for best practices and version compatibility"
        elif "documentation" in issue_lower:
            return "Add comprehensive documentation and inline comments"
        else:
            return "Review code quality and follow best practices"
    
    def _prioritize_suggestions(self, suggestions: List[str]) -> List[Dict[str, Any]]:
        """Prioritize suggestions by importance"""
        prioritized = []
        
        for i, suggestion in enumerate(suggestions):
            priority = self._calculate_suggestion_priority(suggestion)
            prioritized.append({
                "description": suggestion,
                "priority": priority,
                "effort": self._estimate_effort(suggestion),
                "impact": self._estimate_impact(suggestion)
            })
        
        # Sort by priority (highest first)
        prioritized.sort(key=lambda x: x["priority"], reverse=True)
        return prioritized
    
    def _calculate_suggestion_priority(self, suggestion: str) -> int:
        """Calculate priority score for a suggestion (0-100)"""
        priority = 50  # Base priority
        
        suggestion_lower = suggestion.lower()
        
        # Security-related suggestions get high priority
        if any(word in suggestion_lower for word in ["security", "vulnerability", "auth"]):
            priority += 30
        
        # Performance-related suggestions get medium-high priority
        if any(word in suggestion_lower for word in ["performance", "optimization", "efficiency"]):
            priority += 20
        
        # API-related suggestions get medium priority
        if any(word in suggestion_lower for word in ["api", "version", "update"]):
            priority += 15
        
        # Documentation suggestions get lower priority
        if any(word in suggestion_lower for word in ["documentation", "comment", "readme"]):
            priority += 5
        
        return min(priority, 100)
    
    def _estimate_effort(self, suggestion: str) -> str:
        """Estimate effort required to implement suggestion"""
        suggestion_lower = suggestion.lower()
        
        if any(word in suggestion_lower for word in ["simple", "add", "update", "change"]):
            return "low"
        elif any(word in suggestion_lower for word in ["refactor", "restructure", "optimize"]):
            return "medium"
        elif any(word in suggestion_lower for word in ["rewrite", "major", "complete"]):
            return "high"
        else:
            return "medium"
    
    def _estimate_impact(self, suggestion: str) -> str:
        """Estimate impact of implementing suggestion"""
        suggestion_lower = suggestion.lower()
        
        if any(word in suggestion_lower for word in ["security", "critical", "vulnerability"]):
            return "high"
        elif any(word in suggestion_lower for word in ["performance", "efficiency", "user experience"]):
            return "medium"
        elif any(word in suggestion_lower for word in ["documentation", "readability", "maintainability"]):
            return "low"
        else:
            return "medium"
    
    def _identify_strengths(self, ai_analysis: Dict[str, Any], preprocessed_data: Dict[str, Any]) -> List[str]:
        """Identify code strengths"""
        strengths = []
        
        # Check code structure
        metadata = preprocessed_data.get("metadata", {})
        if metadata.get("functions"):
            strengths.append(f"Good function organization with {len(metadata['functions'])} functions")
        
        if metadata.get("classes"):
            strengths.append(f"Object-oriented design with {len(metadata['classes'])} classes")
        
        # Check for good practices
        if "import" in str(metadata.get("imports", [])):
            strengths.append("Proper dependency management")
        
        # Check code quality
        if ai_analysis.get("score", 0) > 80:
            strengths.append("High overall code quality")
        elif ai_analysis.get("score", 0) > 60:
            strengths.append("Acceptable code quality with room for improvement")
        
        return strengths
    
    def _categorize_feedback(self, feedback: Dict[str, Any]) -> Dict[str, Any]:
        """Categorize feedback by type"""
        categories = {
            "security": {"issues": [], "suggestions": []},
            "performance": {"issues": [], "suggestions": []},
            "code_quality": {"issues": [], "suggestions": []},
            "api_integration": {"issues": [], "suggestions": []},
            "documentation": {"issues": [], "suggestions": []}
        }
        
        # Categorize issues
        for issue in feedback.get("issues", []):
            category = issue.get("category", "code_quality")
            if category in categories:
                categories[category]["issues"].append(issue)
        
        # Categorize suggestions
        for suggestion in feedback.get("suggestions", []):
            description = suggestion.get("description", "").lower()
            category = self._classify_issue_category(description)
            if category in categories:
                categories[category]["suggestions"].append(suggestion)
        
        return categories
    
    def _generate_recommendations(self, ai_analysis: Dict[str, Any], preprocessed_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Generate actionable recommendations"""
        recommendations = []
        
        # Add AI-generated suggestions
        if "suggestions" in ai_analysis:
            for suggestion in ai_analysis["suggestions"]:
                recommendations.append({
                    "type": "improvement",
                    "description": suggestion,
                    "source": "ai_analysis",
                    "priority": "medium"
                })
        
        # Add language-specific recommendations
        language = preprocessed_data.get("language", "unknown")
        language_recs = self._get_language_recommendations(language)
        recommendations.extend(language_recs)
        
        # Add API-specific recommendations
        api_recs = self._get_api_recommendations(preprocessed_data)
        recommendations.extend(api_recs)
        
        return recommendations
    
    def _get_language_recommendations(self, language: str) -> List[Dict[str, Any]]:
        """Get language-specific recommendations"""
        recommendations = []
        
        if language in ["javascript", "typescript"]:
            recommendations.extend([
                {
                    "type": "best_practice",
                    "description": "Use TypeScript for better type safety and developer experience",
                    "source": "language_analysis",
                    "priority": "medium"
                },
                {
                    "type": "best_practice",
                    "description": "Implement proper error handling with try-catch blocks",
                    "source": "language_analysis",
                    "priority": "high"
                }
            ])
        elif language == "python":
            recommendations.extend([
                {
                    "type": "best_practice",
                    "description": "Add type hints for better code documentation",
                    "source": "language_analysis",
                    "priority": "medium"
                },
                {
                    "type": "best_practice",
                    "description": "Use virtual environments for dependency management",
                    "source": "language_analysis",
                    "priority": "medium"
                }
            ])
        elif language == "docker":
            recommendations.extend([
                {
                    "type": "best_practice",
                    "description": "Use multi-stage builds to reduce image size",
                    "source": "language_analysis",
                    "priority": "medium"
                },
                {
                    "type": "security",
                    "description": "Run containers as non-root user for security",
                    "source": "language_analysis",
                    "priority": "high"
                }
            ])
        
        return recommendations
    
    def _get_api_recommendations(self, preprocessed_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Get API-specific recommendations"""
        recommendations = []
        
        # Check for API patterns in the code
        code_content = preprocessed_data.get("cleaned_code", "")
        
        if "http://" in code_content:
            recommendations.append({
                "type": "security",
                "description": "Use HTTPS instead of HTTP for API calls",
                "source": "api_analysis",
                "priority": "high"
            })
        
        if "api_key" in code_content.lower() or "password" in code_content.lower():
            recommendations.append({
                "type": "security",
                "description": "Ensure API keys and passwords are stored securely (use environment variables)",
                "source": "api_analysis",
                "priority": "critical"
            })
        
        return recommendations
    
    def _calculate_priority_score(self, feedback: Dict[str, Any]) -> int:
        """Calculate overall priority score (0-100)"""
        score = 0
        
        # Base score from overall quality
        score += feedback.get("overall_score", 50) * 0.3
        
        # Add points for critical issues
        critical_issues = [issue for issue in feedback.get("issues", []) 
                          if issue.get("severity") == "critical"]
        score += len(critical_issues) * 10
        
        # Add points for high priority issues
        high_issues = [issue for issue in feedback.get("issues", []) 
                      if issue.get("severity") == "high"]
        score += len(high_issues) * 5
        
        # Subtract points for strengths
        strengths = len(feedback.get("strengths", []))
        score -= strengths * 2
        
        return max(0, min(100, int(score)))
    
    def _determine_human_review(self, feedback: Dict[str, Any]) -> bool:
        """Determine if human review is required"""
        # Check for critical issues
        critical_issues = [issue for issue in feedback.get("issues", []) 
                          if issue.get("severity") == "critical"]
        
        if critical_issues:
            return True
        
        # Check overall score
        if feedback.get("overall_score", 0) < 60:
            return True
        
        # Check for security issues
        security_issues = [issue for issue in feedback.get("issues", []) 
                          if issue.get("category") == "security"]
        
        if security_issues:
            return True
        
        return False
    
    def _generate_summary(self, feedback: Dict[str, Any], priority_score: int) -> str:
        """Generate human-readable summary"""
        overall_score = feedback.get("overall_score", 0)
        total_issues = len(feedback.get("issues", []))
        total_suggestions = len(feedback.get("suggestions", []))
        
        summary = f"Code review completed with an overall score of {overall_score}/100. "
        
        if total_issues == 0:
            summary += "No issues were found. "
        else:
            summary += f"Found {total_issues} issue(s) that need attention. "
        
        if total_suggestions > 0:
            summary += f"Generated {total_suggestions} improvement suggestion(s). "
        
        if priority_score > 80:
            summary += "This code requires immediate attention due to high priority issues."
        elif priority_score > 60:
            summary += "This code has moderate priority issues that should be addressed soon."
        else:
            summary += "This code has low priority issues that can be addressed during regular maintenance."
        
        return summary
    
    def _load_feedback_templates(self) -> Dict[str, Any]:
        """Load feedback templates"""
        return {
            "security": {
                "critical": "Critical security vulnerability detected: {issue}",
                "high": "High security concern: {issue}",
                "medium": "Security consideration: {issue}",
                "low": "Security note: {issue}"
            },
            "performance": {
                "critical": "Critical performance issue: {issue}",
                "high": "Performance optimization needed: {issue}",
                "medium": "Performance consideration: {issue}",
                "low": "Performance note: {issue}"
            }
        }
    
    def _get_fallback_feedback(self) -> Dict[str, Any]:
        """Get fallback feedback when generation fails"""
        return {
            "feedback": {
                "overall_score": 50,
                "categories": {},
                "issues": [{"description": "Feedback generation failed", "category": "system", "severity": "medium"}],
                "strengths": [],
                "suggestions": ["Manual review recommended due to system error"]
            },
            "recommendations": [],
            "priority_score": 75,
            "human_review_required": True,
            "summary": "Feedback generation encountered an error. Manual review is recommended.",
            "generated_at": datetime.utcnow().isoformat(),
            "metadata": {}
        }


# Global feedback generator instance
feedback_generator = FeedbackGenerator()
