"""
Memory Manager for SimuLife Agents
Handles vector-based memory storage and retrieval using FAISS.
"""

from sentence_transformers import SentenceTransformer
import faiss
import numpy as np
from collections import Counter, defaultdict
from heapq import nlargest
from datetime import datetime
from typing import List, Dict, Any, Optional

EMBEDDING_DIM = 384  # of all-MiniLM-L6-v2
_encoders: Dict[Any, Any] = {}


def encoder(model_name: str) -> Any:
    """The text encoder, loaded once and shared by everyone."""
    key = (SentenceTransformer, model_name)
    if key not in _encoders:
        _encoders[key] = SentenceTransformer(model_name)
    return _encoders[key]


class Memory:
    """Represents a single memory with metadata."""
    
    def __init__(self, content: str, importance: float = 1.0, emotion: str = "neutral", 
                 day: int = 0, memory_type: str = "experience"):
        self.content = content
        self.importance = importance
        self.emotion = emotion
        self.day = day
        self.memory_type = memory_type  # experience, reflection, goal, relationship
        self.timestamp = datetime.now()
        
    def to_dict(self) -> Dict[str, Any]:
        return {
            "content": self.content,
            "importance": self.importance,
            "emotion": self.emotion,
            "day": self.day,
            "memory_type": self.memory_type,
            "timestamp": self.timestamp.isoformat()
        }


class MemoryManager:
    """
    Manages vector-based memory storage and retrieval for an agent.

    The same thing happening again within a month is nothing new, so it is kept once.
    """

    SAME_OLD = 30  # days
    
    def __init__(self, agent_name: str, model_name: str = "all-MiniLM-L6-v2"):
        self.agent_name = agent_name
        self.today = 0  # the engine keeps this up to date
        self._last_kept: Dict[str, int] = {}  # what was remembered on which day
        self.model_name = model_name
        self.memories: List[Memory] = []
        # Kept up to date with every memory, so that looking back stays fast after years
        self._by_day: Dict[int, List[Memory]] = defaultdict(list)
        self._by_type: Dict[str, List[Memory]] = defaultdict(list)
        self._emotions: Counter = Counter()
        self._total_importance = 0.0
        # Search by meaning, filled when someone first searches
        self.index = faiss.IndexFlatL2(EMBEDDING_DIM)

    def store_memory(self, content: str, importance: float = 1.0, 
                    emotion: str = "neutral", day: Optional[int] = None,
                    memory_type: str = "experience") -> None:
        """Store a new memory, of today unless a day is given."""
        day = self.today if day is None else day
        if 0 <= day - self._last_kept.get(content, -self.SAME_OLD) < self.SAME_OLD:
            return
        self._keep(Memory(content, importance, emotion, day, memory_type))

    def _keep(self, memory: Memory) -> None:
        self.memories.append(memory)
        self._last_kept[memory.content] = memory.day
        self._by_day[memory.day].append(memory)
        self._by_type[memory.memory_type].append(memory)
        self._emotions[memory.emotion] += 1
        self._total_importance += memory.importance

    def recall_memories(self, query: str, top_k: int = 5, 
                       memory_type: Optional[str] = None,
                       min_importance: float = 0.0) -> List[Memory]:
        """Retrieve relevant memories based on query."""
        if len(self.memories) == 0:
            return []
        
        # Bring the index up to date. People repeat themselves, so each text is encoded once.
        model = encoder(self.model_name)
        new_texts = [memory.content for memory in self.memories[self.index.ntotal:]]
        if new_texts:
            unique = list(dict.fromkeys(new_texts))
            vectors = dict(zip(unique, model.encode(unique)))
            self.index.add(np.array([vectors[text] for text in new_texts], dtype=np.float32))
        
        query_embedding = model.encode([query])[0]
        
        # Search FAISS index
        distances, indices = self.index.search(
            np.array([query_embedding], dtype=np.float32), 
            min(top_k * 2, len(self.memories))  # Get more results to filter
        )
        
        # Filter and rank results
        relevant_memories = []
        for i, idx in enumerate(indices[0]):
            if idx < len(self.memories):
                memory = self.memories[idx]
                
                # Apply filters
                if memory_type and memory.memory_type != memory_type:
                    continue
                if memory.importance < min_importance:
                    continue
                
                relevant_memories.append(memory)
                
                if len(relevant_memories) >= top_k:
                    break
        
        return relevant_memories

    def get_recent_memories(self, days: int = 3, limit: int = 10) -> List[Memory]:
        """Get recent memories from the last N days."""
        cutoff_day = max(self._by_day, default=0) - days
        
        recent = [m for day, memories in self._by_day.items() if day >= cutoff_day for m in memories]
        return nlargest(limit, recent, key=lambda x: (x.day, x.importance))

    def get_important_memories(self, threshold: float = 0.7, limit: int = 10) -> List[Memory]:
        """Get the most important memories."""
        important = [m for m in self.memories if m.importance >= threshold]
        important.sort(key=lambda x: x.importance, reverse=True)
        
        return important[:limit]

    def get_memories_by_type(self, memory_type: str, limit: int = 10) -> List[Memory]:
        """Get memories of a specific type."""
        return nlargest(limit, self._by_type.get(memory_type, []), key=lambda x: (x.day, x.importance))

    def reflect_on_memories(self, reflection_prompt: str) -> str:
        """Create a reflection based on stored memories."""
        recent_memories = self.get_recent_memories(days=7)
        important_memories = self.get_important_memories(threshold=0.6)
        
        # Combine unique memories
        all_memories = list({m.content: m for m in recent_memories + important_memories}.values())
        
        if not all_memories:
            return "I have no significant memories to reflect upon."
        
        # Create reflection context
        memory_text = "\n".join([f"- {m.content} (Day {m.day}, {m.emotion})" 
                                for m in all_memories[:10]])
        
        return f"Reflecting on recent experiences:\n{memory_text}"

    def state_to_save(self) -> Dict[str, Any]:
        """Only the memories themselves. Everything else follows from them."""
        return {"agent_name": self.agent_name, "model_name": self.model_name, "memories": self.memories}

    def restore_state(self, state: Dict[str, Any]) -> None:
        self.__init__(state["agent_name"], state["model_name"])
        for memory in state["memories"]:
            self._keep(memory)
        self.today = max(self._by_day, default=0)

    def get_memory_stats(self) -> Dict[str, Any]:
        """Get statistics about stored memories."""
        if not self.memories:
            return {"total_memories": 0}
        
        return {
            "total_memories": len(self.memories),
            "memory_types": {kind: len(memories) for kind, memories in self._by_type.items()},
            "avg_importance": self._total_importance / len(self.memories),
            "emotion_distribution": dict(self._emotions),
            "day_range": (min(self._by_day), max(self._by_day))
        }
