from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum, auto
from typing import Any, Callable, Dict, List, Optional

from src.lexer.incremental_lexer import IncrementalLexer, LexicalToken, TokenType
from src.parser.incremental_parser import IncrementalParser, ParseResult, Status
from src.runtime.runtime import ExecutionRuntime, StreamOutput


class PipelineEventType(Enum):
    TOKEN_RECEIVED = auto()
    LEXER_TOKEN = auto()
    STATEMENT_COMPLETED = auto()
    EXECUTION_STARTED = auto()
    EXECUTION_FINISHED = auto()
    OUTPUT = auto()
    ERROR = auto()


@dataclass
class PipelineEvent:
    event_type: PipelineEventType
    timestamp: float = 0.0
    detail: str = ""
    data: Any = None


@dataclass
class StatementTiming:
    statement: str
    token_complete_time: float
    parse_complete_time: float
    exec_start_time: float
    exec_end_time: float


class CustomBackend:
    def __init__(self, runtime: Optional[ExecutionRuntime] = None):
        self.lexer = IncrementalLexer()
        self.parser = IncrementalParser()
        self.runtime = runtime or ExecutionRuntime()
        self._events: List[PipelineEvent] = []
        self._timings: List[StatementTiming] = []
        self._event_callback: Optional[Callable] = None
        self._current_tokens: List[str] = []
        self._statement_start_time: float = 0.0

    def set_event_callback(self, callback: Callable):
        self._event_callback = callback
        self.runtime.set_event_callback(
            lambda ev: self._emit(
                PipelineEventType.EXECUTION_FINISHED, detail=ev.detail, data=ev
            )
        )

    def _emit(self, event_type: PipelineEventType, detail: str = "", data: Any = None):
        now = datetime.now().timestamp()
        event = PipelineEvent(
            event_type=event_type,
            timestamp=now,
            detail=detail,
            data=data,
        )
        self._events.append(event)
        if self._event_callback:
            self._event_callback(event)

    def get_events(self) -> List[PipelineEvent]:
        return list(self._events)

    def get_timings(self) -> List[StatementTiming]:
        return list(self._timings)

    def push_fragment(self, fragment: bytes) -> Optional[str]:
        timestamp = datetime.now().timestamp()

        self._emit(PipelineEventType.TOKEN_RECEIVED, detail=fragment.decode("utf-8", errors="replace"))

        lexical_tokens = self.lexer.push_fragment(fragment)

        for lt in lexical_tokens:
            self._emit(PipelineEventType.LEXER_TOKEN, detail=f"{lt.type.name}:{lt.value}")

            result = self.parser.push_token(lt)

            if result.status == Status.COMPLETE and result.node is not None:
                self._emit(PipelineEventType.STATEMENT_COMPLETED, detail=str(result.node))

                self._emit(PipelineEventType.EXECUTION_STARTED)
                try:
                    self.runtime.execute(result.node)
                except Exception as e:
                    self._emit(PipelineEventType.ERROR, detail=str(e))
                    return str(e)

            elif result.status == Status.ERROR:
                self._emit(PipelineEventType.ERROR, detail=result.message)
                return result.message

        return None

    def flush(self) -> Optional[str]:
        tokens = self.lexer.flush()
        for lt in tokens:
            self._emit(PipelineEventType.LEXER_TOKEN, detail=f"{lt.type.name}:{lt.value}")
            result = self.parser.push_token(lt)
            if result.status == Status.COMPLETE and result.node:
                self._emit(PipelineEventType.EXECUTION_STARTED)
                try:
                    self.runtime.execute(result.node)
                except Exception as e:
                    self._emit(PipelineEventType.ERROR, detail=str(e))
                    return str(e)

        result = self.parser.flush()
        if result.status == Status.COMPLETE and result.node:
            self._emit(PipelineEventType.EXECUTION_STARTED)
            try:
                self.runtime.execute(result.node)
            except Exception as e:
                self._emit(PipelineEventType.ERROR, detail=str(e))
                return str(e)

        return None

    def get_output(self) -> str:
        return self.runtime.output.get_output()

    def reset(self):
        self.lexer = IncrementalLexer()
        self.parser = IncrementalParser()
        self.runtime = ExecutionRuntime()
        self._events.clear()
        self._timings.clear()
