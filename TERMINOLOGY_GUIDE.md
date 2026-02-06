# Terminology Management System

## Overview

The system now includes a **terminology dictionary** to ensure consistent and accurate Mongolian translations across all AI-generated content.

## How It Works

### 1. Terminology File Location
```
src/prompts/terminology.txt
```

This file contains:
- Financial terms (English → Mongolian)
- Academic/research terms
- Common mistakes to avoid
- Translation rules

### 2. Where Terminology Is Used

The terminology is automatically injected into all LLM prompts:

| Component | File | Purpose |
|-----------|------|---------|
| **Topic Translation** | `src/research/literature_review.py` | Translates English topics to Mongolian keywords for UFE search |
| **Literature Synthesis** | `src/research/literature_review.py` | Generates Mongolian literature review summaries |
| **Report Generation** | `src/llm/writer_agent.py` | Drafts final research reports in Mongolian |
| **Agent Conversations** | `src/adk_app/agent.py` | Ensures consistent terminology in chat |

### 3. How to Add New Terms

Edit `src/prompts/terminology.txt`:

```
## Financial Terms
- Your new term = Mongolian translation
- Another term = монгол орчуулга
```

**Format rules:**
- One term per line
- Use `=` to separate English and Mongolian
- Group related terms under section headers (`## Financial Terms`, `## Academic Terms`)
- Add context or notes as needed

### 4. Example: Adding a New Term

```markdown
## Financial Terms
- Quantitative easing = тоон хөнгөлөлт
- Tapering = багцын хөтөлбөр хэмжээ бууруулах
```

Then restart the application. The LLM will immediately use these translations.

### 5. Common Translation Patterns

#### Use Full Forms + Abbreviations
```
❌ Bad: ЖДҮ
✅ Good: ЖДҮ (жижиг дунд үйлдвэр)
```

#### Maintain Cyrillic Script
```
❌ Bad: GDP өссөн
✅ Good: ДНБ (дотоодын нийт бүтээгдэхүүн) өссөн
```

#### Use Established Terms
```
❌ Bad: зээлийн эрсдэлийн дамжуулалт (awkward)
✅ Good: зээлийн эрсдэлийн нөлөөлөл
```

## Testing Translations

After updating terminology:

1. **Test topic translation:**
```bash
source .venv/bin/activate
python -c "
from google import genai
from src.config import cfg
from src.research.literature_review import translate_topic_to_mongolian

c = cfg()
client = genai.Client(api_key=c['GOOGLE_API_KEY'])

result = translate_topic_to_mongolian(
    client=client,
    topic='Credit risk transmission to SME defaults'
)
print(result)
"
```

Expected output should use terms from terminology.txt:
```
зээлийн эрсдэл дамжуулалт ЖДҮ жижиг дунд үйлдвэр төлбөрийн чадваргүйдэл...
```

2. **Test in full literature review:**
```bash
python -c "
from google import genai
from src.config import cfg
from src.research.literature_review import run_literature_review

c = cfg()
client = genai.Client(api_key=c['GOOGLE_API_KEY'])

review = run_literature_review(
    topic='Monetary policy impact on credit markets',
    domain_guard='Finance research',
    gemini=client,
    ufe_email=c.get('UFE_REPOSITORY_EMAIL'),
    ufe_password=c.get('UFE_REPOSITORY_PASSWORD'),
    language='mn'
)

print(review.summary[:500])  # Check terminology
"
```

## Common Issues

### Issue: LLM still using wrong translations

**Cause:** Cache may be active

**Solution:**
```bash
# Restart the application
# Or clear Python cache
rm -rf src/**/__pycache__
rm -rf src/**/*.pyc
```

### Issue: Terminology not appearing in output

**Check:**
1. File exists: `src/prompts/terminology.txt`
2. File has correct encoding (UTF-8)
3. Terms are formatted correctly (`English = Монгол`)

### Issue: Mixed terminology in same document

**Cause:** Multiple LLM calls with different prompts

**Solution:** Ensure all prompts include terminology:
- Check `literature_review.py` - both translation functions
- Check `writer_agent.py` - report drafting
- Check `agent.py` - conversational instructions

## Maintenance

### Regular Updates

Review terminology quarterly:
1. Collect feedback from researchers
2. Identify commonly mistranslated terms
3. Add to `terminology.txt`
4. Document in `## Common Mistakes to AVOID` section

### Quality Checklist

When adding new terms:
- [ ] Term is used consistently in academic literature
- [ ] Translation verified with native Mongolian speakers
- [ ] Examples added if term is ambiguous
- [ ] Related terms added (synonyms, related concepts)

## Advanced: Context-Specific Terminology

For specialized sub-domains, you can create separate terminology files:

```
src/prompts/terminology_banking.txt
src/prompts/terminology_markets.txt
```

Then load conditionally:
```python
if topic_category == "banking":
    terminology = load_prompt("terminology_banking.txt")
else:
    terminology = load_prompt("terminology.txt")
```

## Reference: Current Term Count

As of last update:
- Financial terms: ~60
- Academic terms: ~100
- Total: ~160 terms

## Support

If you encounter persistent translation issues:
1. Check logs for LLM input/output
2. Verify terminology file is being loaded
3. Test with simple example first
4. Report issue with specific term causing problems
