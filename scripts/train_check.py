"""One training step with each file of ``mapme dataset``, to prove that TRL can read them.

Usage: python scripts/train_check.py FOLDER   (needs trl and torch; workflow "Live models")
Uses a tiny model with random weights: this checks the files, not whether training helps.
"""

import sys
from pathlib import Path

from datasets import load_dataset
from transformers import AutoTokenizer
from trl import DPOConfig, DPOTrainer, KTOConfig, KTOTrainer, SFTConfig, SFTTrainer

MODEL = "trl-internal-testing/tiny-Qwen3ForCausalLM"
TRAINERS = {
    "sft": (SFTTrainer, SFTConfig),
    "kto": (KTOTrainer, KTOConfig),
    "dpo": (DPOTrainer, DPOConfig),
}

folder = Path(sys.argv[1])
tokenizer = AutoTokenizer.from_pretrained(MODEL)
for name, (trainer_class, config_class) in TRAINERS.items():
    data = load_dataset("json", data_files=str(folder / f"{name}.jsonl"), split="train")
    print(name, len(data), "rows, columns", data.column_names, flush=True)
    if name == "sft":
        text = tokenizer.apply_chat_template(data[0]["messages"], tokenize=False)
        assert "<think>\n" in text and "6200" in text, "the chat template dropped the reasoning"
        print(text[:400])
    config = config_class(
        output_dir=f"/tmp/train-{name}",
        max_steps=1,
        per_device_train_batch_size=2,
        max_length=512,
        report_to="none",
        use_cpu=True,
    )
    trainer = trainer_class(
        model=MODEL, args=config, train_dataset=data, processing_class=tokenizer
    )
    result = trainer.train()
    print(name, "one step done, loss", result.training_loss, flush=True)
