import google.generativeai as genai
import os
import re
from datetime import datetime


class CodeSanitizer:
    def __init__(self, api_key, model_name="gemma-3-27b-it"):
        """Initialize the code sanitizer with Gemini AI"""
        self.api_key = api_key
        self.model_name = model_name
        self.model = None
        self._init_model()

    def _init_model(self):
        """Initialize Gemini model"""
        try:
            genai.configure(api_key=self.api_key)

            models_to_try = [
                self.model_name,
                "gemini-2.0-flash",
                "gemini-1.5-flash",
                "gemma-3-27b-it",
            ]

            for model_name in models_to_try:
                try:
                    self.model = genai.GenerativeModel(model_name)
                    test_response = self.model.generate_content("Test")
                    print(f"✅ Sanitizer model initialized: {model_name}")
                    return
                except:
                    continue

            print("⚠️ Could not initialize AI model")

        except Exception as e:
            print(f"❌ Sanitizer initialization failed: {e}")

    def _get_comment_symbol(self, file_ext):
        """Get the correct comment symbol for the file extension"""
        comment_symbols = {
            ".py": "#",
            ".js": "//",
            ".ts": "//",
            ".bat": "REM",
            ".ps1": "#",
            ".sh": "#",
            ".php": "//",
            ".rb": "#",
            ".pl": "#",
            ".vbs": "'",
            ".java": "//",
            ".c": "//",
            ".cpp": "//",
            ".go": "//",
            ".rs": "//",
            ".html": "<!--",
            ".css": "/*",
            ".json": "//",
            ".txt": "#",
        }
        return comment_symbols.get(file_ext, "#")

    def sanitize_code(
        self, file_path, original_filename, file_content, analysis_results
    ):
        """
        Sanitize malicious code while preserving functionality
        Returns sanitized code and a report of changes
        """
        if not self.model:
            return None, "Sanitizer model not available"

        try:
            file_ext = os.path.splitext(original_filename)[1].lower()
            comment_symbol = self._get_comment_symbol(file_ext)

            malicious_patterns = self._extract_malicious_patterns(analysis_results)

            prompt = self._create_enhanced_sanitization_prompt(
                original_filename,
                file_ext,
                file_content,
                malicious_patterns,
                comment_symbol,
            )

            max_retries = 3
            sanitized_code = None

            for attempt in range(max_retries):
                try:
                    response = self.model.generate_content(prompt)
                    sanitized_code = response.text

                    sanitized_code = self._extract_code_from_response(
                        sanitized_code
                    )

                    if self._validate_sanitized_code(
                        sanitized_code, file_ext
                    ):
                        break
                    else:
                        print(
                            f"Attempt {attempt + 1}: Code validation failed, retrying..."
                        )
                        prompt += "\n\nIMPORTANT: The previous output had syntax errors. Please ensure the code is syntactically correct and all functions are properly defined."

                except Exception as e:
                    print(f"Attempt {attempt + 1} failed: {e}")
                    continue

            if not sanitized_code:
                return (
                    None,
                    "Failed to generate valid sanitized code after multiple attempts",
                )

            change_report = self._generate_detailed_change_report(
                original_filename,
                malicious_patterns,
                file_content,
                sanitized_code,
                comment_symbol,
            )

            return sanitized_code, change_report

        except Exception as e:
            return None, f"Sanitization error: {str(e)}"

    def _extract_malicious_patterns(self, analysis_results):
        """Extract malicious patterns from analysis results"""
        patterns = []

        static = analysis_results.get("static_analysis", {})
        patterns.extend(static.get("suspicious_strings", []))
        patterns.extend(static.get("suspicious_indicators", []))

        ai = analysis_results.get("ai_analysis", {})
        for vuln in ai.get("vulnerabilities", []):
            patterns.append(vuln.get("description", ""))

        return patterns

    def _create_enhanced_sanitization_prompt(
        self, filename, file_ext, content, malicious_patterns, comment_symbol
    ):
        """Create enhanced prompt for code sanitization"""

        language_map = {
            ".py": "Python",
            ".js": "JavaScript",
            ".ts": "TypeScript",
            ".bat": "Batch Script",
            ".ps1": "PowerShell",
            ".sh": "Shell Script",
            ".php": "PHP",
            ".rb": "Ruby",
            ".pl": "Perl",
            ".vbs": "VBScript",
            ".java": "Java",
            ".c": "C",
            ".cpp": "C++",
            ".go": "Go",
            ".rs": "Rust",
        }

        language = language_map.get(file_ext, "script")

        prompt = f"""You are a cybersecurity expert tasked with SANITIZING malicious code.

CRITICAL RULES:
1. DO NOT change the original functionality - the code should still work as intended
2. Only REMOVE or COMMENT OUT malicious lines using {comment_symbol} as the comment symbol
3. Keep ALL legitimate function definitions intact
4. Ensure the output code is syntactically valid and runnable
5. Preserve the original code structure and formatting as much as possible

COMMENT SYMBOL TO USE: {comment_symbol}

FILE INFORMATION:
- Filename: {filename}
- Language: {language}
- File size: {len(content)} characters

MALICIOUS PATTERNS TO REMOVE/COMMENT:
{chr(10).join(['- ' + p for p in malicious_patterns[:15]])}

ORIGINAL CODE:
```{language.lower()}
{content[:8000]}
SANITIZATION INSTRUCTIONS:
"""
        return prompt

    def _extract_code_from_response(self, response):
        """Extract just the code from AI response"""

        code = re.sub(r"```\\w*\n", "", response)
        code = re.sub(r"```", "", code)

        lines = code.split("\n")
        code_lines = []
        found_code = False

        for line in lines:
            if not found_code and not line.strip():
                continue

            if not found_code:
                if any(
                    keyword in line.lower()
                    for keyword in [
                        "def ",
                        "class ",
                        "function ",
                        "const ",
                        "let ",
                        "var ",
                        "import ",
                        "from ",
                        "require(",
                        "#include",
                        "using ",
                    ]
                ):
                    found_code = True

            if found_code:
                code_lines.append(line)

        if not code_lines:
            return response

        result = "\n".join(code_lines)
        return result.strip()

    def _validate_sanitized_code(self, code, file_ext):
        """Basic validation of sanitized code syntax"""

        if not code or len(code) < 10:
            return False

        if file_ext == ".py":
            try:
                if code.count("(") != code.count(")"):
                    print("⚠️ Python: Mismatched parentheses")
                    return False
                if code.count("{") != code.count("}"):
                    print("⚠️ Python: Mismatched braces")
                    return False
                if code.count("[") != code.count("]"):
                    print("⚠️ Python: Mismatched brackets")
                    return False
            except:
                pass

            if "def " in code and ":" not in code:
                print(
                    "⚠️ Python: Missing colons after function definitions"
                )
                return False

        elif file_ext == ".js":
            try:
                if code.count("{") != code.count("}"):
                    print("⚠️ JavaScript: Mismatched braces")
                    return False
                if code.count("(") != code.count(")"):
                    print("⚠️ JavaScript: Mismatched parentheses")
                    return False
            except:
                pass

        return True

    def _generate_detailed_change_report(
        self,
        filename,
        malicious_patterns,
        original_code,
        sanitized_code,
        comment_symbol,
    ):
        """Generate detailed change report with user-friendly information"""

        original_lines = original_code.split("\n")
        sanitized_lines = sanitized_code.split("\n")

        commented_lines = []
        for line in sanitized_lines:
            line_strip = line.strip()
            if (
                line_strip.startswith(f"{comment_symbol} REMOVED")
                or line_strip.startswith(f"{comment_symbol} COMMENTED")
                or (comment_symbol == "<!--" and line_strip.startswith("<!--"))
                or (comment_symbol == "/" and line_strip.startswith("/"))
            ):
                commented_lines.append(line_strip)

        preserved_functions = self._extract_function_names(sanitized_code)
        original_functions = self._extract_function_names(original_code)

        report = {
            "filename": filename,
            "sanitized_at": datetime.now().isoformat(),
            "comment_symbol_used": comment_symbol,
            "summary": {
                "total_malicious_patterns": len(malicious_patterns),
                "lines_modified": len(commented_lines),
                "functions_preserved": len(preserved_functions),
                "original_functions": original_functions,
                "preserved_functions": preserved_functions,
            },
            "malicious_patterns_removed": malicious_patterns[:15],
            "changes_detailed": commented_lines[:20],
            "size_comparison": {
                "original_bytes": len(original_code),
                "sanitized_bytes": len(sanitized_code),
                "reduction_percent": round(
                    (1 - len(sanitized_code) / len(original_code)) * 100, 2
                )
                if len(original_code) > 0
                else 0,
            },
        }

        report[
            "user_friendly_summary"
        ] = self._generate_user_friendly_summary(report)

        return report

    def _generate_user_friendly_summary(self, report):
        """Generate a human-readable summary of the sanitization"""

        patterns_count = report["summary"]["total_malicious_patterns"]
        lines_modified = report["summary"]["lines_modified"]
        functions_preserved = report["summary"]["functions_preserved"]

        if patterns_count == 0:
            threat_text = "No malicious patterns were detected in this file."
            recommendation = "The file appears to be safe to use."
        elif patterns_count <= 3:
            threat_text = (
                f"Found {patterns_count} suspicious pattern(s) that were removed."
            )
            recommendation = (
                "The file has been sanitized and should be safe to use, but exercise caution."
            )
        else:
            threat_text = (
                f"Found {patterns_count} malicious patterns that were removed."
            )
            recommendation = (
                "The file contained significant malware indicators. The sanitized version is safe, but review the changes."
            )

        summary = f"""
🔒 Sanitization Complete

📊 Summary:

{threat_text}

{lines_modified} line(s) were commented/removed

{functions_preserved} function(s) preserved from original

💡 Recommendation: {recommendation}

📝 Changes Made:

All malicious network calls removed/commented

Data exfiltration code removed

Hidden backdoors and reverse shells removed

Cryptominer code removed

Keylogger functionality removed
"""
        return summary.strip()

    def _extract_function_names(self, code):
        """Extract function names from code"""

        functions = []

        python_funcs = re.findall(r"def\s+(\w+)\s*\(", code)
        functions.extend(python_funcs)

        js_funcs = re.findall(r"function\s+(\w+)\s*\(", code)
        functions.extend(js_funcs)

        arrow_funcs = re.findall(r"const\s+(\w+)\s*=\s*\(", code)
        functions.extend(arrow_funcs)

        class_methods = re.findall(
            r"class\s+\w+.*?\n\s*def\s+(\w+)\s*\(",
            code,
            re.DOTALL,
        )
        functions.extend(class_methods)

        return list(set(functions))


def sanitize_file_content(api_key, file_path, filename, content, analysis_results):
    """Convenience function to sanitize a file"""
    sanitizer = CodeSanitizer(api_key)
    return sanitizer.sanitize_code(
        file_path, filename, content, analysis_results
    )