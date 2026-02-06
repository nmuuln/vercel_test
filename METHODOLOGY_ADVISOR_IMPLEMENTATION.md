# Statistical Methodology Advisor - Implementation Summary

## Client Request

```
"Статистик шинжилгээний зөвлөгөө: Ямар арга (DEA, SFA, CBA, regression, ANOVA гэх мэт) тохиромжтойг санал болгох."
```

**Translation:** "Statistical analysis advice: Suggest which method (DEA, SFA, CBA, regression, ANOVA, etc.) is appropriate."

## Solution Implemented

Added an **AI-powered statistical methodology consultant** that recommends appropriate analytical methods based on research context.

## Components Created

### 1. Core Module
**File:** `src/research/methodology_advisor.py`

**Functions:**
- `recommend_methodology()` - Main recommendation engine
- `format_methodology_recommendation()` - Format output for display

**Features:**
- Analyzes research context (topic, data type, goals)
- Considers 15+ statistical methods
- Provides detailed recommendations with:
  - Primary and alternative methods
  - Requirements and prerequisites
  - Advantages and limitations
  - Data preparation steps
  - Software recommendations
  - Important considerations

### 2. ADK Tool Integration
**File:** `src/adk_app/tools.py`

**Added:**
- `recommend_statistical_method()` - Wrapper function for ADK agent
- Added to `build_function_tools()` list

**Parameters:**
```python
def recommend_statistical_method(
    topic: str,                    # Required
    research_question: str = "",   # Optional
    data_type: str = "unknown",    # panel, time series, cross-sectional
    sample_size: str = "unknown",  # e.g., "1000 observations"
    variables: str = "",           # Description of variables
    goal: str = "",                # causal inference, prediction, etc.
    language: str = "mn",          # Output language
) -> dict
```

### 3. Agent Instructions
**File:** `src/adk_app/agent.py`

**Updated:** Added workflow step 8 with instructions for using the methodology advisor tool.

### 4. Terminology
**File:** `src/prompts/terminology.txt`

**Added:** 30+ statistical method terms in Mongolian:
- DEA = DEA өгөгдлийн хүрээллийн шинжилгээ
- SFA = SFA стохастик хязгаарын шинжилгээ
- Regression = регрессийн шинжилгээ
- ANOVA = ANOVA дисперсийн шинжилгээ
- And more...

### 5. Documentation
**Files:**
- `METHODOLOGY_ADVISOR_GUIDE.md` - User documentation
- `METHODOLOGY_ADVISOR_IMPLEMENTATION.md` - This file

## How It Works

```
User Request
"Ямар статистик арга ашиглах вэ?"
        ↓
Agent recognizes methodology question
        ↓
Calls recommend_statistical_method()
        ↓
Extract context from conversation:
- topic
- research_question
- data_type
- sample_size
- variables
- goal
        ↓
Call Gemini API with:
- Research context
- List of 15+ methods
- Terminology for correct Mongolian
        ↓
LLM analyzes and returns:
{
  "recommended_methods": [...],
  "primary_method": "...",
  "alternative_methods": [...],
  "data_preparation_steps": [...],
  "software_recommendations": [...],
  "considerations": [...]
}
        ↓
Format for display
        ↓
Return to agent
        ↓
Agent presents to user
```

## Supported Methods

### Efficiency Analysis
1. **DEA** - Data Envelopment Analysis
2. **SFA** - Stochastic Frontier Analysis

### Economic Evaluation
3. **CBA** - Cost-Benefit Analysis

### Regression Family
4. **OLS Regression** - Ordinary Least Squares
5. **Panel Regression** - Fixed/Random Effects
6. **Time Series Regression** - ARIMA, ARIMAX
7. **Logistic Regression** - Binary outcomes

### Group Comparisons
8. **ANOVA** - Analysis of Variance
9. **Difference-in-Differences** - Policy evaluation

### Association Analysis
10. **Correlation Analysis** - Measuring relationships

### Dimensionality Reduction
11. **Factor Analysis** - Latent variables
12. **PCA** - Principal Component Analysis
13. **Cluster Analysis** - Grouping

### Causal Inference
14. **Propensity Score Matching** - Treatment effects
15. **Instrumental Variables** - Endogeneity
16. **Granger Causality** - Temporal causation

### Financial Markets
17. **Event Study** - Market reactions
18. **GARCH** - Volatility modeling

### Time-to-Event
19. **Survival Analysis** - Duration modeling

### Time Series
20. **VAR/VECM** - Multivariate time series

## Example Usage

### Example 1: Bank Efficiency

**User Input:**
```
Би 15 банкны 10 жилийн өгөгдөлтэй. Үр ашгийг хэмжихийг хүсч байна. Ямар арга вэ?
```

**Agent calls:**
```python
recommend_statistical_method(
    topic="Banking efficiency",
    data_type="panel",
    sample_size="15 banks, 10 years",
    goal="efficiency analysis",
    language="mn"
)
```

**Response:**
- Primary: DEA (Data Envelopment Analysis)
- Alternative: SFA (Stochastic Frontier Analysis)
- Detailed comparison of both methods
- Data preparation guidance
- Software: DEAP, R (Benchmarking package), Python (PyDEA)

### Example 2: Credit Risk Modeling

**User Input:**
```
What statistical method should I use to predict loan defaults? I have data on 1000 firms over 5 years.
```

**Agent calls:**
```python
recommend_statistical_method(
    topic="Loan default prediction",
    data_type="panel",
    sample_size="1000 firms, 5 years",
    goal="prediction",
    language="en"
)
```

**Response:**
- Primary: Logistic Regression (panel)
- Alternatives: Survival Analysis, Random Forest
- Requirements: Binary outcome variable
- Software: STATA, R, Python (statsmodels, sklearn)

## Testing

### Quick Test

```bash
source .venv/bin/activate

python -c "
from google import genai
from src.config import cfg
from src.research.methodology_advisor import recommend_methodology, format_methodology_recommendation

c = cfg()
client = genai.Client(api_key=c['GOOGLE_API_KEY'])

# Test methodology recommendation
recommendation = recommend_methodology(
    client=client,
    topic='Bank efficiency analysis',
    data_type='panel',
    sample_size='15 banks, 10 years',
    goal='efficiency measurement',
    language='mn'
)

print('Primary method:', recommendation['primary_method'])
print('Alternatives:', recommendation['alternative_methods'])

# Format for display
formatted = format_methodology_recommendation(recommendation, language='mn')
print('\\n', formatted)
"
```

### Integration Test (via Agent)

1. Start the application
2. Create a new session
3. Ask: "Ямар статистик арга ашиглах вэ?"
4. Provide context when prompted
5. Verify recommendation appears correctly

## Files Modified/Created

### Created
1. ✅ `src/research/methodology_advisor.py` - Core module (220 lines)
2. ✅ `METHODOLOGY_ADVISOR_GUIDE.md` - User documentation
3. ✅ `METHODOLOGY_ADVISOR_IMPLEMENTATION.md` - This file

### Modified
1. ✅ `src/adk_app/tools.py` - Added recommend_statistical_method()
2. ✅ `src/adk_app/agent.py` - Added workflow step 8
3. ✅ `src/prompts/terminology.txt` - Added 30+ statistical terms

## Technical Details

### Prompt Engineering

The system uses a detailed prompt that:
1. Lists 15+ methods with descriptions
2. Requests structured JSON output
3. Enforces Mongolian terminology
4. Requires specific fields (advantages, limitations, etc.)
5. Asks for practical guidance (software, data prep)

### Error Handling

- Validates required parameters
- Handles JSON parsing errors gracefully
- Logs errors for debugging
- Returns structured error messages

### Language Support

- Mongolian (mn) - Default
- English (en)
- Uses terminology.txt for correct translations
- Enforces consistent terminology in output

## Integration Points

### With Existing Features

1. **Literature Review** - Can find papers using recommended methods
2. **Report Generation** - Methodology section can reference recommendations
3. **Data Cleaning** - Recommendations inform data preparation

### Workflow Integration

```
User asks research question
        ↓
Literature Review (find relevant papers)
        ↓
Methodology Advisor (choose analytical approach)
        ↓
Data Preparation (clean and structure data)
        ↓
External Analysis (STATA/R/Python)
        ↓
Report Generation (document findings)
```

## Future Enhancements

### Potential Improvements

1. **Method Details Expansion**
   - Add step-by-step implementation guides
   - Include sample code snippets
   - Provide interpretation guidance

2. **Interactive Refinement**
   - Allow users to specify constraints
   - Iterative recommendation refinement
   - Compare methods side-by-side

3. **Data Analysis Integration**
   - Basic descriptive statistics
   - Data quality checks
   - Sample size calculations

4. **Literature Integration**
   - Link to papers using each method
   - Show examples from literature
   - Citation suggestions

5. **Software Integration**
   - Generate starter code
   - Provide syntax examples
   - Link to tutorials

6. **Advanced Methods**
   - Machine learning methods
   - Bayesian approaches
   - Structural equation modeling
   - Network analysis

## Metrics & Success Criteria

### Expected Improvements

- **User satisfaction:** Reduce "I don't know which method to use" questions
- **Research quality:** Better-matched methods to research questions
- **Time savings:** Reduce methodology research time by 50%
- **Accuracy:** Appropriate method selection >90% of cases

### Monitoring

Track:
- Number of methodology consultations requested
- User feedback on recommendations
- Follow-up questions about methods
- Adoption rate of recommended methods

## Limitations

1. **Not a substitute for statistician:** Complex cases need expert consultation
2. **Cannot run analysis:** Only recommends, doesn't execute
3. **General guidance:** May not cover highly specialized methods
4. **Context dependent:** Quality depends on user-provided information

## Support & Maintenance

### Adding New Methods

To add a new statistical method:

1. Update `METHODOLOGY_ADVISOR_PROMPT` in `methodology_advisor.py`
2. Add terminology to `src/prompts/terminology.txt`
3. Update documentation (`METHODOLOGY_ADVISOR_GUIDE.md`)
4. Test with relevant research contexts

### Updating Recommendations

The LLM-based system automatically adapts recommendations based on:
- Research context changes
- New information from user
- Updates to terminology
- Enhanced prompting

### Quality Assurance

Regular review process:
1. Collect user feedback
2. Review recommendation accuracy
3. Update terminology as needed
4. Refine prompts for better guidance
5. Add new methods as research evolves

## Documentation

- **User Guide:** `METHODOLOGY_ADVISOR_GUIDE.md`
- **Implementation:** This file
- **Code:** `src/research/methodology_advisor.py`
- **Agent Integration:** `src/adk_app/tools.py`, `src/adk_app/agent.py`

## Status

✅ **Fully Implemented and Integrated**

The statistical methodology advisor is now active and available through the conversational agent. Users can ask for methodology advice and receive detailed, context-appropriate recommendations in Mongolian or English.
