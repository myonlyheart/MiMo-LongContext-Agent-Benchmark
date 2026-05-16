"""Large codebase analysis module.

Traverses 50-500 file repositories performing:
- Global architecture analysis
- Security vulnerability scanning
- Code redundancy detection
- Interface audit and refactoring suggestions
"""

import asyncio
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from collections import defaultdict

from ..core.api_client import MiMoClient, CompletionRequest, ChatMessage


@dataclass
class FileAnalysis:
    path: str
    language: str
    lines: int
    functions: list[str] = field(default_factory=list)
    imports: list[str] = field(default_factory=list)
    issues: list[str] = field(default_factory=list)
    complexity_score: float = 0.0


@dataclass
class CodebaseReport:
    total_files: int
    total_lines: int
    languages: dict
    structure: dict
    security_issues: list[str]
    redundancy_suggestions: list[str]
    architecture_summary: str
    token_usage: dict


class CodebaseAnalyzer:
    """Analyzes large code repositories using MiMo for deep understanding."""

    SUPPORTED_EXTENSIONS = {
        ".py": "Python", ".js": "JavaScript", ".ts": "TypeScript",
        ".tsx": "TypeScript React", ".jsx": "JavaScript React",
        ".go": "Go", ".rs": "Rust", ".java": "Java", ".kt": "Kotlin",
        ".cpp": "C++", ".c": "C", ".h": "C Header", ".cs": "C#",
        ".swift": "Swift", ".vue": "Vue", ".sql": "SQL",
        ".yaml": "YAML", ".yml": "YAML", ".toml": "TOML",
        ".json": "JSON", ".md": "Markdown",
    }

    SKIP_DIRS = {
        ".git", "node_modules", "__pycache__", ".venv", "venv",
        "target", "build", "dist", ".next", ".cache", "vendor",
        "coverage", ".pytest_cache", ".mypy_cache",
    }

    def __init__(self, client: MiMoClient):
        self.client = client
        self.file_analyses: dict[str, FileAnalysis] = {}
        self._file_contents: dict[str, str] = {}

    def scan_repository(self, root_path: str, max_files: int = 500) -> list[str]:
        root = Path(root_path)
        files = []
        for entry in root.rglob("*"):
            if not entry.is_file():
                continue
            if any(d in self.SKIP_DIRS for d in entry.parts):
                continue
            ext = entry.suffix.lower()
            if ext in self.SUPPORTED_EXTENSIONS:
                files.append((str(entry), entry.stat().st_size))
        files.sort(key=lambda x: x[1], reverse=True)
        return [f for f, _ in files[:max_files]]

    def analyze_file_local(self, file_path: str) -> FileAnalysis:
        path = Path(file_path)
        ext = path.suffix.lower()
        language = self.SUPPORTED_EXTENSIONS.get(ext, "Unknown")
        try:
            content = path.read_text(encoding="utf-8", errors="replace")
        except Exception:
            return FileAnalysis(path=str(path), language=language, lines=0)

        lines = content.count("\n") + 1
        self._file_contents[str(path)] = content
        functions = self._extract_functions(content, ext)
        imports = self._extract_imports(content, ext)
        issues = self._local_issue_scan(content)
        complexity = self._estimate_complexity(content)

        analysis = FileAnalysis(
            path=str(path), language=language, lines=lines,
            functions=functions, imports=imports,
            issues=issues, complexity_score=complexity,
        )
        self.file_analyses[str(path)] = analysis
        return analysis

    def scan_all_local(self, file_paths: list[str]) -> list[FileAnalysis]:
        return [self.analyze_file_local(fp) for fp in file_paths]

    async def analyze_architecture(self, file_paths: list[str]) -> dict:
        summaries = []
        for fp in file_paths[:100]:
            a = self.file_analyses.get(fp)
            if a:
                summaries.append(
                    f"- {a.path} ({a.language}, {a.lines}L, "
                    f"{len(a.functions)} funcs)"
                )
        if not summaries:
            return {"architecture_analysis": "No files to analyze", "tokens_used": 0}

        prompt = (
            "Analyze this codebase architecture:\n"
            "1. Overall architecture pattern\n"
            "2. Key modules and responsibilities\n"
            "3. Data flow between modules\n"
            "4. Potential architectural issues\n\n"
            "Files:\n" + "\n".join(summaries[:200])
        )
        req = CompletionRequest(
            messages=[ChatMessage(role="user", content=prompt)],
            model=self.client.model, max_tokens=3000, temperature=0.3,
        )
        resp = await self.client.complete(req)
        return {"architecture_analysis": resp.content, "tokens_used": resp.usage.total_tokens}

    async def scan_security(self, file_paths: list[str]) -> dict:
        suspicious = []
        for fp in file_paths:
            a = self.file_analyses.get(fp)
            if a and a.issues:
                content = self._file_contents.get(fp, "")
                suspicious.append(
                    f"File: {fp}\nIssues: {a.issues}\n```\n{content[:3000]}\n```"
                )
        if not suspicious:
            return {"security_analysis": "No issues found", "tokens_used": 0}

        prompt = (
            "Review for security vulnerabilities (SQL injection, XSS, "
            "hardcoded secrets, path traversal, insecure deserialization, "
            f"missing auth checks):\n\n" + "\n\n".join(suspicious[:10])
        )
        req = CompletionRequest(
            messages=[ChatMessage(role="user", content=prompt)],
            model=self.client.model, max_tokens=3000, temperature=0.2,
        )
        resp = await self.client.complete(req)
        return {"security_analysis": resp.content, "tokens_used": resp.usage.total_tokens}

    async def detect_redundancy(self, file_paths: list[str]) -> dict:
        similar = []
        for fp in file_paths[:50]:
            content = self._file_contents.get(fp, "")
            if 50 < len(content) < 2000:
                similar.append(f"// {fp}\n{content[:1500]}")
        if len(similar) < 2:
            return {"redundancy_analysis": "Not enough comparable files", "tokens_used": 0}

        prompt = (
            "Identify: 1) Duplicate/near-duplicate code, "
            "2) Functions to extract into shared utilities, "
            "3) Dead code or unused imports:\n\n" + "\n\n".join(similar[:15])
        )
        req = CompletionRequest(
            messages=[ChatMessage(role="user", content=prompt)],
            model=self.client.model, max_tokens=2000, temperature=0.3,
        )
        resp = await self.client.complete(req)
        return {"redundancy_analysis": resp.content, "tokens_used": resp.usage.total_tokens}

    async def suggest_refactors(self, file_paths: list[str]) -> dict:
        complex_files = []
        for fp in file_paths:
            a = self.file_analyses.get(fp)
            if a and a.complexity_score > 5:
                content = self._file_contents.get(fp, "")
                complex_files.append(
                    f"// {fp} (complexity: {a.complexity_score:.1f})\n{content[:2000]}"
                )
        if not complex_files:
            return {"refactor_analysis": "No complex files found", "tokens_used": 0}

        prompt = (
            "Suggest refactoring for readability, modularity, "
            "error handling, naming, patterns:\n\n" + "\n\n".join(complex_files[:8])
        )
        req = CompletionRequest(
            messages=[ChatMessage(role="user", content=prompt)],
            model=self.client.model, max_tokens=3000, temperature=0.3,
        )
        resp = await self.client.complete(req)
        return {"refactor_analysis": resp.content, "tokens_used": resp.usage.total_tokens}

    async def run_full_analysis(self, root_path: str) -> CodebaseReport:
        print(f"Scanning: {root_path}")
        file_paths = self.scan_repository(root_path)
        print(f"Found {len(file_paths)} source files")

        print("Phase 1: Local static analysis...")
        self.scan_all_local(file_paths)
        total_lines = sum(a.lines for a in self.file_analyses.values())
        languages = defaultdict(int)
        for a in self.file_analyses.values():
            languages[a.language] += 1

        print("Phase 2: AI-powered deep analysis...")
        arch, security, redundancy, refactor = await asyncio.gather(
            self.analyze_architecture(file_paths),
            self.scan_security(file_paths),
            self.detect_redundancy(file_paths),
            self.suggest_refactors(file_paths),
        )

        total_tokens = sum(
            r.get("tokens_used", 0) for r in [arch, security, redundancy, refactor]
        )

        all_issues = []
        for a in self.file_analyses.values():
            all_issues.extend(a.issues)

        return CodebaseReport(
            total_files=len(file_paths),
            total_lines=total_lines,
            languages=dict(languages),
            structure=arch,
            security_issues=all_issues,
            redundancy_suggestions=[],
            architecture_summary=arch.get("architecture_analysis", ""),
            token_usage={
                "total": total_tokens,
                "arch": arch.get("tokens_used", 0),
                "security": security.get("tokens_used", 0),
                "redundancy": redundancy.get("tokens_used", 0),
                "refactor": refactor.get("tokens_used", 0),
            },
        )

    def _extract_functions(self, content: str, ext: str) -> list[str]:
        patterns = {
            ".py": r"def\s+(\w+)",
            ".js": r"function\s+(\w+)|const\s+(\w+)\s*=\s*\(.*\)\s*=>",
            ".ts": r"function\s+(\w+)|const\s+(\w+)\s*=\s*\(.*\)\s*=>",
            ".go": r"func\s+(\w+)",
        }
        pat = patterns.get(ext)
        if not pat:
            return []
        matches = re.findall(pat, content)
        result = []
        for m in matches:
            if isinstance(m, tuple):
                result.extend(x for x in m if x)
            else:
                result.append(m)
        return result[:50]

    def _extract_imports(self, content: str, ext: str) -> list[str]:
        patterns = {
            ".py": r"^(?:import\s+(\S+)|from\s+(\S+)\s+import)",
            ".js": r"(?:import\s+.*?\s+from\s+['\"]([^'\"]+)['\"]|require\(['\"]([^'\"]+)['\"]\))",
            ".ts": r"import\s+.*?\s+from\s+['\"]([^'\"]+)['\"]",
            ".go": r"\"([^\"]+)\"",
        }
        pat = patterns.get(ext)
        if not pat:
            return []
        matches = re.findall(pat, content, re.MULTILINE)
        result = []
        for m in matches:
            if isinstance(m, tuple):
                result.extend(x for x in m if x and not x.startswith("."))
            elif m and not m.startswith("."):
                result.append(m)
        return list(set(result))[:30]

    def _local_issue_scan(self, content: str) -> list[str]:
        issues = []
        checks = [
            (r"(?i)(api[_-]?key|secret|password|token)\s*=\s*['\"][^'\"]+['\"]",
             "Hardcoded credential"),
            (r"(?i)eval\s*\(.*\)", "Use of eval() - injection risk"),
            (r"(?i)os\.system\(|subprocess\.call\(.*shell\s*=\s*True",
             "Shell injection risk"),
            (r"(?i)\.innerHTML\s*=|document\.write\(",
             "Potential XSS"),
            (r"SELECT\s+.*\s+FROM\s+.*\+|SELECT\s+.*%\s*[sdf]",
             "Potential SQL injection"),
            (r"(?i)TODO|FIXME|HACK",
             "Unresolved marker"),
        ]
        for pattern, msg in checks:
            if re.search(pattern, content):
                issues.append(msg)
        return issues

    def _estimate_complexity(self, content: str) -> float:
        branches = len(re.findall(
            r'\b(if|elif|for|while|case|catch|except|and|or|\?)\b', content
        ))
        lines = max(content.count("\n"), 1)
        return round(branches / (lines / 100), 1)
