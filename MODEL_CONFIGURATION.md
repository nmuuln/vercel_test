# Gemini Model Configuration - Single Source of Truth

## Overview

All Gemini model names are now centralized in `src/config.py` as a single source of truth. This makes it easy to change the model used across the entire application without modifying multiple files.

## Configuration

### Default Models

Two model constants are defined in `src/config.py`:

```python
GEMINI_FLASH_MODEL = os.getenv("GEMINI_FLASH_MODEL", "gemini-2.0-flash")
GEMINI_PRO_MODEL = os.getenv("GEMINI_PRO_MODEL", "gemini-2.0-pro")
```

**GEMINI_FLASH_MODEL** is used for:
- Research query planning
- Note extraction from articles
- Literature review synthesis
- Report drafting (default)
- ADK agent conversations

**GEMINI_PRO_MODEL** is available for:
- More complex reasoning tasks
- Higher quality outputs when needed

### Environment Variables

You can override the default models by setting environment variables in your `.env` file:

```bash
# Gemini Model Configuration (optional - defaults shown)
GEMINI_FLASH_MODEL=gemini-2.0-flash
GEMINI_PRO_MODEL=gemini-2.0-pro
```

To use a different model across the entire application:

```bash
# Use Gemini 2.5 Flash
GEMINI_FLASH_MODEL=gemini-2.5-flash

# Or use experimental models
GEMINI_FLASH_MODEL=gemini-2.0-flash-exp
```

## Files Updated

All files that previously had hardcoded model names now import from the centralized config:

### ✅ Core Files Updated

1. **`src/config.py`** - Central configuration with model constants
2. **`src/pipeline.py`** - Uses `c["GEMINI_FLASH_MODEL"]`
3. **`src/adk_app/tools.py`** - Uses `config["GEMINI_FLASH_MODEL"]`
4. **`src/adk_app/agent.py`** - Default parameter uses `GEMINI_FLASH_MODEL`
5. **`src/llm/writer_agent.py`** - Default parameter uses `GEMINI_FLASH_MODEL`
6. **`src/research/orchestrator.py`** - Default parameter and calls use `GEMINI_FLASH_MODEL`
7. **`src/research/notes.py`** - Default parameter uses `GEMINI_FLASH_MODEL`
8. **`src/research/literature_review.py`** - Default parameter uses `GEMINI_FLASH_MODEL`

### Import Patterns

**For module-level constants:**
```python
from src.config import GEMINI_FLASH_MODEL, GEMINI_PRO_MODEL

def my_function(model: str = GEMINI_FLASH_MODEL):
    ...
```

**For runtime configuration:**
```python
from src.config import cfg

config = cfg()
model = config["GEMINI_FLASH_MODEL"]
```

## Usage Examples

### Changing Model Globally

**Option 1: Environment Variable**
```bash
# In .env file
GEMINI_FLASH_MODEL=gemini-2.5-flash
```

**Option 2: Programmatic Override**
```python
import os
os.environ["GEMINI_FLASH_MODEL"] = "gemini-2.5-flash"

from src.config import cfg
config = cfg()
# config["GEMINI_FLASH_MODEL"] will now be "gemini-2.5-flash"
```

### Using Different Models for Different Tasks

```python
from src.config import cfg, GEMINI_FLASH_MODEL, GEMINI_PRO_MODEL

config = cfg()

# Fast tasks use Flash
notes = extract_notes(client, text, url, model=GEMINI_FLASH_MODEL)

# Complex tasks use Pro
complex_report = draft_finance_report(
    client=client,
    model=GEMINI_PRO_MODEL,  # Override for this specific call
    ...
)
```

## Benefits

### ✅ Maintainability
- Change model once in config, affects entire application
- No need to search and replace across multiple files
- Clear documentation of which models are available

### ✅ Flexibility
- Easy to switch between model versions
- Can test new models without code changes
- Environment-specific configurations (dev vs prod)

### ✅ Consistency
- All components use the same model by default
- Reduces risk of mismatched model versions
- Clear override pattern when different models needed

## Migration Guide

### Before (Hardcoded)
```python
def my_function(model: str = "gemini-2.0-flash"):
    ...

# Calling with hardcoded model
result = extract_notes(client, text, url, model="gemini-2.0-flash")
```

### After (Centralized)
```python
from src.config import GEMINI_FLASH_MODEL

def my_function(model: str = GEMINI_FLASH_MODEL):
    ...

# Calling with centralized constant
result = extract_notes(client, text, url, model=GEMINI_FLASH_MODEL)
```

## Testing Model Changes

### Test with Gemini 2.5 Flash
```bash
# Update .env
GEMINI_FLASH_MODEL=gemini-2.5-flash

# Run pipeline
python run.py
```

### Test with Different Models per Environment
```bash
# Development (.env.development)
GEMINI_FLASH_MODEL=gemini-2.0-flash-exp

# Production (.env.production)
GEMINI_FLASH_MODEL=gemini-2.0-flash
```

## Available Gemini Models

Current Google Gemini models (as of 2025):

### Flash Models (Fast, Cost-Effective)
- `gemini-2.0-flash` - Current stable Flash model
- `gemini-2.5-flash` - Newer Flash model with improvements
- `gemini-2.0-flash-exp` - Experimental Flash variant

### Pro Models (Higher Quality)
- `gemini-2.0-pro` - Current stable Pro model
- `gemini-2.5-pro` - Newer Pro model (if available)

### Legacy Models
- `gemini-1.5-flash` - Previous generation Flash
- `gemini-1.5-pro` - Previous generation Pro

## Best Practices

### 1. Use Flash for Most Tasks
Flash models are faster and more cost-effective for:
- Research query planning
- Note extraction
- Text summarization
- Most report generation

### 2. Use Pro for Complex Tasks
Consider Pro models for:
- Very long documents (>50k tokens)
- Complex financial analysis
- Critical reports requiring highest quality

### 3. Override Sparingly
The default model should work for 95% of use cases. Only override when you have a specific reason:

```python
# Good: Using default
report = draft_finance_report(client, ...)

# Good: Specific need for Pro model
report = draft_finance_report(client, model=GEMINI_PRO_MODEL, ...)

# Bad: Hardcoding without reason
report = draft_finance_report(client, model="gemini-2.0-flash", ...)
```

### 4. Document Model Choices
When overriding the default model, document why:

```python
# Use Pro model for comprehensive 100+ page literature reviews
review = synthesize_literature(
    client,
    papers,
    model=GEMINI_PRO_MODEL,  # Pro model handles larger context better
)
```

## Troubleshooting

### Model Not Found Error
```
Error: Model 'gemini-2.5-flash' not found
```

**Solution**: Check that the model name is correct and available in your region. Revert to a stable model:
```bash
GEMINI_FLASH_MODEL=gemini-2.0-flash
```

### Different Behavior After Model Change
If output quality changes after switching models:
1. Verify the model version is correct
2. Check if prompts need adjustment for new model
3. Test with known queries to compare results
4. Consider reverting to previous model

### Environment Variable Not Taking Effect
1. Restart the application after changing `.env`
2. Verify no hardcoded overrides in code
3. Check that `.env` file is being loaded
4. Print config to verify: `print(cfg()["GEMINI_FLASH_MODEL"])`

## Future Enhancements

Potential improvements to the model configuration system:

- **Per-Task Model Configuration**: Different models for research vs drafting
- **Model Selection UI**: Web interface to change models without editing files
- **Model Fallback**: Automatically fallback to another model if primary fails
- **Cost Tracking**: Monitor API costs per model type
- **A/B Testing**: Compare outputs from different models

---

**Status**: ✅ IMPLEMENTED

All Gemini model references are now centralized and configurable via environment variables.
