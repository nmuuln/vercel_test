# Gemini API Error Handling Guide

## Common Errors

### 429 RESOURCE_EXHAUSTED
**Cause**: API rate limits exceeded (too many requests in short time)

### 503 MODEL_OVERLOADED
**Cause**: Model capacity limits reached (too many users)

### 503 UNAVAILABLE
**Cause**: Temporary service issues

---

## Solutions Implemented

### 1. ✅ Aggressive Retry Logic (`src/utils/retry.py`)

**Configuration**:
- **Max retries**: 6 attempts (up from 5)
- **Initial delay**: 5 seconds (up from 3s)
- **Backoff factor**: 3x (up from 2.5x)
- **Wait times**: 5s → 15s → 45s → 135s → 405s → 1215s

**How it works**:
```python
@retry_gemini_call  # Automatically retries with exponential backoff
def my_function():
    return client.models.generate_content(...)
```

### 2. ✅ Rate Limiting (`src/utils/retry.py`)

**Default**: 15 calls per minute (conservative for free tier)

**Automatic spacing**: Each API call is automatically delayed to respect rate limits

**How it works**:
- First call: No delay
- Second call: Waits 4 seconds (60/15 = 4s between calls)
- Prevents hitting rate limits before they occur

### 3. ✅ Configurable Rate Limits (`.env`)

**Configure based on your API tier**:

```bash
# Free tier (conservative)
GEMINI_RATE_LIMIT=10

# Free tier (normal)
GEMINI_RATE_LIMIT=15

# Paid tier
GEMINI_RATE_LIMIT=30
```

### 4. ✅ Model Fallback Strategy (`src/config.py`)

**Fallback order**:
1. `gemini-3-flash-preview` (your configured model)
2. `gemini-2.0-flash-exp` (experimental)
3. `gemini-1.5-flash` (stable)
4. `gemini-1.5-flash-8b` (lightweight fallback)

### 5. ✅ Inter-call Delays (`src/research/orchestrator.py`)

**Built-in 0.5s delays** between research operations to reduce API pressure

---

## Quick Fix: If You're Still Hitting Errors

### Option 1: Reduce Rate Limit (Recommended)
```bash
# Edit .env file
GEMINI_RATE_LIMIT=10  # Reduce from 12 to 10

# Or even more conservative
GEMINI_RATE_LIMIT=8
```

### Option 2: Change Model
```bash
# Try a different model that might have more capacity
GEMINI_FLASH_MODEL=gemini-1.5-flash
GEMINI_PRO_MODEL=gemini-1.5-flash
```

### Option 3: Use Stable Models (Most Reliable)
```bash
# Stable models typically have better availability
GEMINI_FLASH_MODEL=gemini-1.5-flash
GEMINI_PRO_MODEL=gemini-1.5-pro
```

---

## Testing Rate Limiting

```bash
source .venv/bin/activate

# Test with current settings
python -c "
from src.config import GEMINI_RATE_LIMIT
from src.utils.retry import get_gemini_rate_limiter

print(f'Rate limit: {GEMINI_RATE_LIMIT} calls/minute')
print(f'Min interval: {60/GEMINI_RATE_LIMIT:.2f} seconds between calls')

limiter = get_gemini_rate_limiter()
print(f'Rate limiter initialized: {limiter.calls_per_minute} calls/min')
"
```

---

## Understanding the Errors

### When 429 Happens
```
Error: 429 RESOURCE_EXHAUSTED
Meaning: You've exceeded your quota
Solution: Reduce GEMINI_RATE_LIMIT or wait 60 seconds
```

### When 503 Happens
```
Error: 503 MODEL_OVERLOADED
Meaning: Too many people using this model right now
Solution:
  1. Retry automatically happens (waits up to 20+ minutes)
  2. Try a different model
  3. Try again during off-peak hours
```

---

## Monitoring API Usage

### Check Retry Behavior
Look for these log messages:
```
WARNING: Attempt 1/7 failed with error: 503 MODEL_OVERLOADED. Retrying in 5.0s...
WARNING: Attempt 2/7 failed with error: 503 MODEL_OVERLOADED. Retrying in 15.0s...
INFO: Initialized Gemini rate limiter: 12 calls/minute
DEBUG: Rate limiting: waiting 2.5s
```

### If Retries Exhaust
```
ERROR: Non-retryable error or max retries reached: 503 MODEL_OVERLOADED
```
**Action**:
1. Wait 5-10 minutes
2. Try a different model
3. Reduce rate limit further

---

## Best Practices

### 1. Start Conservative
```bash
# Use stable models with low rate limits
GEMINI_FLASH_MODEL=gemini-1.5-flash
GEMINI_RATE_LIMIT=10
```

### 2. Gradually Increase
If no errors for a full run, increase:
```bash
GEMINI_RATE_LIMIT=12  # Then 15, then 20, etc.
```

### 3. Monitor Logs
Watch for:
- ✅ `Initialized Gemini rate limiter: X calls/minute` - Good
- ⚠️  `Attempt N/7 failed` - Retrying (okay)
- ❌ `max retries reached` - Need to adjust settings

### 4. Use Experimental Models Carefully
```bash
# Experimental models may have less capacity
GEMINI_FLASH_MODEL=gemini-3-flash-preview  # May be overloaded

# Stable models are more reliable
GEMINI_FLASH_MODEL=gemini-1.5-flash  # More stable
```

### 5. Off-Peak Usage
Try running during:
- Late night / early morning in US timezones
- Weekends
- Non-business hours

---

## Current Configuration

Your current setup:
```bash
GEMINI_FLASH_MODEL=gemini-3-flash-preview
GEMINI_PRO_MODEL=gemini-3-flash-preview
GEMINI_RATE_LIMIT=12
```

**Recommendations**:
1. ✅ Rate limit of 12 is reasonable
2. ⚠️  `gemini-3-flash-preview` is experimental - may have capacity issues
3. **Suggested**: Try `gemini-1.5-flash` if you continue having issues

---

## Advanced: Parallel vs Sequential

### Current Behavior (Sequential)
```
API Call 1 → Wait 5s → API Call 2 → Wait 5s → API Call 3
```
✅ Slower but safer (respects rate limits)

### If You Want Faster (Not Recommended)
Increase rate limit but risk more errors:
```bash
GEMINI_RATE_LIMIT=30  # Faster but risky
```

---

## Emergency: Immediate Fix

If you're in the middle of a run and hitting errors:

### 1. Stop the current process (Ctrl+C)

### 2. Update .env:
```bash
GEMINI_RATE_LIMIT=8
GEMINI_FLASH_MODEL=gemini-1.5-flash
```

### 3. Wait 2 minutes

### 4. Restart your process

This should dramatically reduce error rates.

---

## Summary

| Issue | Solution | Location |
|-------|----------|----------|
| Too many 429 errors | Reduce `GEMINI_RATE_LIMIT` | `.env` |
| Too many 503 errors | Change model to `gemini-1.5-flash` | `.env` |
| Still failing | Wait 5-10 minutes, try off-peak | - |
| Need faster | Increase `GEMINI_RATE_LIMIT` gradually | `.env` |

**Current Status**: ✅ All error handling mechanisms are in place and active.

---

**Last Updated**: 2025-01-29
**Retry Logic**: 6 attempts with 3x exponential backoff
**Rate Limiting**: Active, configurable via `.env`
