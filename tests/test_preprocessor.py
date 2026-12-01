"""
Unit tests for the code preprocessor
"""

from app.core.preprocessor import code_preprocessor


def test_preprocess_python_extracts_metadata():
    code = (
        "import requests\n\n"
        "class Client:\n"
        "    def fetch(self):\n"
        "        return requests.get('https://api.example.com')\n"
    )
    result = code_preprocessor.preprocess_code(code, "src/client.py")
    assert result["preprocessing_status"] == "success"
    assert result["language"] == "python"
    assert "requests" in result["metadata"]["imports"]
    assert "Client" in result["metadata"]["classes"]
    assert "fetch" in result["metadata"]["functions"]
    assert result["code_hash"]


def test_preprocess_json_valid():
    result = code_preprocessor.preprocess_code('{"a": 1, "b": [2, 3]}', None, "json")
    assert result["metadata"]["json_structure"] == "valid"


def test_validate_code_flags_eval():
    result = code_preprocessor.validate_code("eval(user_input)", "python")
    assert result["is_valid"] is False
    assert any("Security risk" in i for i in result["issues"])


def test_validate_code_flags_python_syntax_error():
    result = code_preprocessor.validate_code("def broken(:", "python")
    assert result["is_valid"] is False


def test_validate_code_clean_python():
    result = code_preprocessor.validate_code("x = 1\nprint(x)\n", "python")
    assert result["is_valid"] is True
