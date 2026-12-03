from nonoha_engine.runtime_config import RuntimeConfig
import nonoha_engine
import audio_nodes
import cv_nodes
import user_nodes
import genai_nodes
import nonoha_sealed

if __name__ == "__main__":
    import os
    import sys

    nonoha_engine.run(
        RuntimeConfig(
            app_dir=os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else None,
            graph_key=nonoha_sealed.GRAPH_KEY,
            full_tokens=nonoha_sealed.FULL_TOKENS,
            anonymous_level="use",
            external_plugins=False,
            default_host="0.0.0.0",
            inspector_enabled=False,
            app_id="otoshigure-7fe62b22",
            builtin_plugins=(audio_nodes, cv_nodes, user_nodes, genai_nodes,),
        )
    )
