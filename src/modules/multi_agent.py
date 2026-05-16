"""Multi-Agent orchestration module with 4 specialized agents."""

import asyncio
from enum import Enum
from dataclasses import dataclass, field

from ..core.api_client import MiMoClient, CompletionRequest, ChatMessage


class AgentRole(Enum):
    DECOMPOSER = "requirement_decomposer"
    CODER = "code_generator"
    REVIEWER = "error_detector"
    DOCUMENTER = "documentation_generator"


AGENT_SYSTEM_PROMPTS = {
    AgentRole.DECOMPOSER:
        "You are a senior system architect. Break down complex requirements "
        "into clear, actionable sub-tasks. Output as a numbered task list "
        "with dependencies noted.",
    AgentRole.CODER:
        "You are an expert software engineer. Write clean, well-structured "
        "code based on the given task. Include error handling and follow "
        "best practices. Output code only.",
    AgentRole.REVIEWER:
        "You are a senior code reviewer. Find bugs, security issues, "
        "performance problems, and style violations. Be specific.",
    AgentRole.DOCUMENTER:
        "You are a technical writer. Generate clear API documentation, "
        "usage examples, and architecture descriptions.",
}


@dataclass
class AgentTask:
    role: AgentRole
    input_text: str
    context: str = ""


@dataclass
class AgentResult:
    role: AgentRole
    output: str
    tokens_used: int
    latency_ms: float
    success: bool
    error: str = ""


class MultiAgentOrchestrator:
    """Orchestrates multiple specialized agents for complex tasks."""

    def __init__(self, client: MiMoClient, max_concurrency: int = 4):
        self.client = client
        self._semaphore = asyncio.Semaphore(max_concurrency)
        self.results: list[AgentResult] = []

    async def run_agent(self, task: AgentTask) -> AgentResult:
        async with self._semaphore:
            system_prompt = AGENT_SYSTEM_PROMPTS.get(task.role, "")
            messages = [ChatMessage(role="system", content=system_prompt)]
            if task.context:
                messages.append(ChatMessage(role="user", content=f"Context: {task.context}"))
            messages.append(ChatMessage(role="user", content=task.input_text))

            req = CompletionRequest(
                messages=messages,
                model=self.client.model,
                max_tokens=4000,
                temperature=0.3 if task.role != AgentRole.CODER else 0.2,
            )
            try:
                resp = await self.client.complete(req)
                result = AgentResult(
                    role=task.role, output=resp.content,
                    tokens_used=resp.usage.total_tokens,
                    latency_ms=resp.latency_ms, success=True,
                )
                self.results.append(result)
                return result
            except Exception as e:
                result = AgentResult(
                    role=task.role, output="", tokens_used=0,
                    latency_ms=0, success=False, error=str(e),
                )
                self.results.append(result)
                return result

    async def run_pipeline(self, requirement: str) -> dict:
        decomp_result = await self.run_agent(
            AgentTask(role=AgentRole.DECOMPOSER, input_text=requirement)
        )
        if not decomp_result.success:
            return {"error": f"Decomposer failed: {decomp_result.error}"}

        code_task = AgentTask(
            role=AgentRole.CODER,
            input_text=f"Implement:\n{decomp_result.output}",
            context=requirement,
        )
        doc_task = AgentTask(
            role=AgentRole.DOCUMENTER,
            input_text=f"Create docs outline for: {requirement}",
        )
        code_result, doc_outline = await asyncio.gather(
            self.run_agent(code_task), self.run_agent(doc_task),
        )

        review_result = await self.run_agent(AgentTask(
            role=AgentRole.REVIEWER,
            input_text=f"Review this code:\n```\n{code_result.output[:8000]}\n```",
        ))

        final_doc = await self.run_agent(AgentTask(
            role=AgentRole.DOCUMENTER,
            input_text=(
                f"Generate API docs:\n"
                f"Requirement: {requirement}\n"
                f"Code:\n```\n{code_result.output[:5000]}\n```\n"
                f"Review: {review_result.output[:2000]}"
            ),
        ))

        all_r = [decomp_result, code_result, doc_outline, review_result, final_doc]
        return {
            "requirement": requirement,
            "decomposition": decomp_result.output,
            "generated_code": code_result.output,
            "code_review": review_result.output,
            "documentation": final_doc.output,
            "total_tokens": sum(r.tokens_used for r in all_r if r.success),
            "total_latency_ms": round(sum(r.latency_ms for r in all_r if r.success), 1),
            "all_success": all(r.success for r in all_r),
        }

    async def run_concurrent(self, requirements: list[str], max_parallel: int = 5) -> list[dict]:
        sem = asyncio.Semaphore(max_parallel)
        async def bounded(req):
            async with sem:
                return await self.run_pipeline(req)
        return await asyncio.gather(*[bounded(r) for r in requirements], return_exceptions=True)

    async def stress_test(self, requirements: list[str], rounds: int = 5, concurrency: int = 10) -> list[dict]:
        all_results = []
        for _ in range(rounds):
            results = await self.run_concurrent(requirements, max_parallel=concurrency)
            all_results.extend(results)
        return all_results

    def get_stats(self) -> dict:
        if not self.results:
            return {"error": "No results"}
        succeeded = [r for r in self.results if r.success]
        failed = [r for r in self.results if not r.success]
        total_tokens = sum(r.tokens_used for r in succeeded)
        avg_latency = (sum(r.latency_ms for r in succeeded) / len(succeeded)) if succeeded else 0

        by_role = {}
        for role in AgentRole:
            rr = [r for r in self.results if r.role == role]
            by_role[role.value] = {
                "total": len(rr),
                "success": sum(1 for r in rr if r.success),
                "avg_latency_ms": round(
                    sum(r.latency_ms for r in rr if r.success) / max(sum(1 for r in rr if r.success), 1), 1
                ),
            }

        return {
            "total_agent_calls": len(self.results),
            "success_rate": round(len(succeeded) / len(self.results) * 100, 1),
            "total_tokens": total_tokens,
            "avg_latency_ms": round(avg_latency, 1),
            "by_role": by_role,
            "errors": [r.error for r in failed if r.error],
        }
