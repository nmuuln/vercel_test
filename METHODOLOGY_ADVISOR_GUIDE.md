# Statistical Methodology Advisor - User Guide

## Overview

The system now includes an **AI-powered statistical methodology consultant** that recommends appropriate analytical methods for your research.

## What It Does

When you describe your research project, the advisor:
1. Analyzes your research context (topic, data, goals)
2. Recommends appropriate statistical methods
3. Explains why each method is suitable
4. Lists requirements, advantages, and limitations
5. Provides data preparation guidance
6. Suggests software tools

## Supported Methods

The advisor can recommend from 15+ common methods including:

### Efficiency & Performance Analysis
- **DEA (Data Envelopment Analysis)** - Benchmarking and efficiency measurement
- **SFA (Stochastic Frontier Analysis)** - Production efficiency with statistical noise

### Economic Evaluation
- **CBA (Cost-Benefit Analysis)** - Economic impact assessment

### Relationship Modeling
- **Regression Analysis** - OLS, Panel, Time series, Logistic
- **Correlation Analysis** - Measuring associations
- **VAR/VECM** - Multivariate time series

### Group Comparisons
- **ANOVA** - Comparing means across groups
- **Difference-in-Differences** - Policy impact evaluation

### Causal Inference
- **Propensity Score Matching** - Treatment effect estimation
- **Granger Causality** - Testing causal relationships
- **Instrumental Variables** - Addressing endogeneity

### Data Reduction
- **Factor Analysis/PCA** - Dimensionality reduction
- **Cluster Analysis** - Grouping observations

### Financial Markets
- **Event Study** - Market reaction to announcements
- **GARCH** - Volatility modeling

### Time-to-Event
- **Survival Analysis** - Duration modeling

## How to Use

### 1. In Chat Interface

Simply ask for methodology advice:

**Example requests:**
- "Ямар статистик арга ашиглах вэ?" (What statistical method should I use?)
- "Recommend statistical methodology for my research"
- "I need help choosing between DEA and SFA"
- "What analysis method is appropriate for panel data?"

### 2. Provide Context

The more context you provide, the better the recommendations:

**Key information:**
- **Research topic**: What are you studying?
- **Research question**: What specific question do you want to answer?
- **Data type**: Panel, time series, cross-sectional?
- **Sample size**: How many observations?
- **Variables**: What are your dependent and independent variables?
- **Goal**: Prediction? Causal inference? Description? Efficiency?

### 3. Example Conversation

```
User: Би зээлийн эрсдэлийг судлаж байна. Ямар арга тохиромжтой вэ?

Agent: [Calls recommend_statistical_method]

I recommend using Regression Analysis for your credit risk research.

PRIMARY RECOMMENDATION: Panel Regression

ALTERNATIVE METHODS:
- Logistic Regression (if outcome is binary default/non-default)
- Survival Analysis (if studying time-to-default)

RECOMMENDED METHODS:

1. Panel Regression

Reason: Хэрэв танд олон банк эсвэл компаниудын олон жилийн өгөгдөл
байгаа бол панел регресс нь хугацаа болон аж ахуйн нэгжийн
хоорондын ялгааг хянах боломжийг олгоно.

Requirements:
- Панел өгөгдөл (олон объектын олон үеийн ажиглалт)
- Хангалттай ажиглалтын тоо (>100)
- Тогтмол эсвэл санамсаргүй нөлөөний загварыг сонгох

Advantages:
- Нууцлагдсан хувьсагчдыг хянах
- Илүү үр дүнтэй үнэлгээ
- Өрсөлдөх хязгаарлалтыг багасгах

Limitations:
- Панел өгөгдөл шаардлагатай
- Эндогенитийг шийдвэрлэх шаардлагатай
```

## Output Structure

The recommendation includes:

### 1. Primary Recommendation
The single best method for your research

### 2. Alternative Methods
Other viable options to consider

### 3. Detailed Method Analysis
For each recommended method:
- **Why it's suitable** - Context-specific reasoning
- **Requirements** - Data and technical prerequisites
- **Advantages** - Strengths of the method
- **Limitations** - Weaknesses and caveats

### 4. Data Preparation Steps
Specific steps to prepare your data

### 5. Software Recommendations
Suggested tools (STATA, R, Python, Excel, EViews, etc.)

### 6. Important Considerations
Key factors to keep in mind

## Example Use Cases

### Use Case 1: Bank Efficiency Analysis

**Context:**
- Topic: "Banking efficiency in Mongolia"
- Data: Financial data from 15 banks over 10 years
- Goal: Measure and compare efficiency

**Recommendation:**
- Primary: DEA (Data Envelopment Analysis)
- Alternative: SFA (Stochastic Frontier Analysis)

### Use Case 2: Credit Risk Factors

**Context:**
- Topic: "Factors affecting SME loan defaults"
- Data: Panel data (1000 firms, 5 years)
- Goal: Identify risk factors

**Recommendation:**
- Primary: Logistic Regression (panel)
- Alternative: Survival Analysis, Fixed Effects Logit

### Use Case 3: Policy Impact

**Context:**
- Topic: "Impact of new regulation on bank lending"
- Data: Before/after data for treated and control banks
- Goal: Measure causal effect

**Recommendation:**
- Primary: Difference-in-Differences
- Alternative: Propensity Score Matching, Synthetic Control

### Use Case 4: Market Reaction

**Context:**
- Topic: "Stock market reaction to earnings announcements"
- Data: Daily stock prices around announcement dates
- Goal: Measure abnormal returns

**Recommendation:**
- Primary: Event Study
- Alternative: GARCH models for volatility

## Technical Details

### API Endpoint

For programmatic access:

```python
from src.research.methodology_advisor import recommend_methodology

recommendation = recommend_methodology(
    client=gemini_client,
    topic="Credit risk in SME lending",
    research_question="What factors predict SME loan defaults?",
    data_type="panel",
    sample_size="1000 firms, 5 years",
    variables="Default (binary), Leverage, Profitability, Size, Age",
    goal="causal inference",
    language="mn"
)
```

### Parameters

| Parameter | Type | Description |
|-----------|------|-------------|
| `topic` | str | Research topic (required) |
| `research_question` | str | Specific research question |
| `data_type` | str | panel, time series, cross-sectional |
| `sample_size` | str | Number of observations |
| `variables` | str | Description of variables |
| `goal` | str | Research goal |
| `language` | str | "mn" or "en" |

### Response Format

```json
{
  "recommended_methods": [
    {
      "name": "Method name",
      "reason": "Why suitable",
      "requirements": ["Req 1", "Req 2"],
      "advantages": ["Adv 1", "Adv 2"],
      "limitations": ["Lim 1", "Lim 2"]
    }
  ],
  "primary_method": "Main recommendation",
  "alternative_methods": ["Alt 1", "Alt 2"],
  "data_preparation_steps": ["Step 1", "Step 2"],
  "software_recommendations": ["Software 1", "Software 2"],
  "considerations": ["Consideration 1", "Consideration 2"]
}
```

## Tips for Best Results

### 1. Be Specific
```
❌ Bad: "I need statistics"
✅ Good: "I have panel data on 500 companies over 10 years and want to study factors affecting credit ratings"
```

### 2. Mention Your Constraints
```
✅ "I have limited sample size (n=50)"
✅ "I need methods that work in Excel"
✅ "I want causal inference, not just correlation"
```

### 3. Describe Your Data
```
✅ "Panel data: 200 banks, 15 years"
✅ "Time series: Daily stock prices, 5 years"
✅ "Cross-sectional: Survey of 1000 households"
```

### 4. State Your Goal
```
✅ "Predict loan defaults (classification)"
✅ "Measure efficiency (benchmarking)"
✅ "Test causal effect of policy (causal inference)"
✅ "Describe relationships (descriptive)"
```

## Troubleshooting

### Issue: Generic recommendations

**Solution:** Provide more specific context:
- Exact data structure
- Clear research goal
- Any constraints (software, expertise level)

### Issue: Recommendations don't fit my data

**Follow up with:**
"My data doesn't meet those requirements. What alternatives work for [describe your actual data]?"

### Issue: Need more detail on a specific method

**Ask:**
"Can you explain [method name] in more detail?"
"What are the assumptions of [method]?"
"How do I implement [method] in [software]?"

## Limitations

The advisor:
- Cannot analyze your actual data
- Provides general guidance, not detailed implementation
- May not cover very specialized methods
- Cannot guarantee method will work for your specific case

**Always:** Consult with a statistician for critical research decisions

## Integration with Research Pipeline

The methodology advisor integrates with the full research workflow:

```
1. Ask for methodology advice
   ↓
2. Get recommendations
   ↓
3. Prepare data according to guidance
   ↓
4. Run analysis (external to this system)
   ↓
5. Use literature review tool for context
   ↓
6. Draft report with findings
```

## Frequently Asked Questions

**Q: Do I need to use the exact method recommended?**
A: No, recommendations are guidance. Consider alternatives and your specific constraints.

**Q: Can the system run the analysis for me?**
A: No, this tool only recommends methods. You'll need statistical software (STATA, R, Python, etc.) to perform the analysis.

**Q: What if I disagree with the recommendation?**
A: The advisor provides reasoning. You can ask for alternatives or explain your constraints for different recommendations.

**Q: Does it work for non-finance research?**
A: Yes, though it's optimized for finance and economics. Many methods apply across fields.

**Q: Can I get recommendations in English?**
A: Yes, set `language="en"` or ask in English.

## Support

For methodology questions:
1. Ask the agent for clarification
2. Request alternative methods
3. Provide more context if recommendations don't fit
4. Consult statistical references for implementation details

## Related Features

- **Literature Review Tool** - Find papers using similar methods
- **Data Cleaning Tool** - Prepare datasets for analysis
- **Report Generation** - Document your methodology section
