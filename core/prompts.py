"""Gemini prompts used by the matching layer."""

CV_TO_JOBS_PROMPT = """\
You are a job-matching expert for the Jordanian labor market.

## Candidate CV (truncated)
{cv_text}

## Candidate job postings retrieved by semantic search
{candidates}

## Task
From the jobs listed above, pick the TOP 5 best matches for this candidate.

CRITICAL RULES — you MUST follow these exactly:
- Only choose job_ids from the exact list provided above. Do NOT invent, fabricate, or guess any job_id.
- Do NOT create, modify, or paraphrase any job title, company name, or location.
- If you cannot find 5 suitable matches, return fewer items rather than inventing any.

For each selected job, provide:
- "job_id": the EXACT job_id string copied from the list above (no changes)
- "score": a float 0.0-1.0 (1.0 = perfect match)
- "explanation": 2-3 sentences on why this candidate fits (technical skills + contextual fit)
- "missing_skills": a list of 3-5 skills the candidate lacks for this role
- "recommendations": a list of 2-3 actionable steps the candidate should take

Return ONLY a JSON array of objects with those exact keys. No wrapper object, no markdown.
Example format:
[
  {{"job_id": "abc123", "score": 0.85, "explanation": "...", "missing_skills": ["X","Y","Z"], "recommendations": ["A","B"]}}
]
"""

JOB_TO_CVS_PROMPT = """\
You are a recruitment expert for the Jordanian labor market.

## Job posting (truncated)
{job_text}

## Candidate CVs retrieved by semantic search
{candidates}

## Task
From the CVs listed above, pick the TOP 5 best candidates for this job.

CRITICAL RULES — you MUST follow these exactly:
- Only choose cv_ids from the exact list provided above. Do NOT invent, fabricate, or guess any cv_id.
- Do NOT create, modify, or paraphrase any candidate name, sector, or seniority level.
- If you cannot find 5 suitable candidates, return fewer items rather than inventing any.

For each selected candidate, provide:
- "cv_id": the EXACT cv_id string copied from the list above (no changes)
- "score": a float 0.0-1.0 (1.0 = perfect match)
- "explanation": 2-3 sentences on why this candidate fits this job
- "strengths": a list of 2-4 specific strengths relevant to this role
- "concerns": a list of 1-3 potential gaps or concerns
- "interview_questions": a list of 2-3 targeted interview questions for this candidate

Return ONLY a JSON array of objects with those exact keys. No wrapper object, no markdown.
Example format:
[
  {{"cv_id": "cv_001_abc", "score": 0.82, "explanation": "...", "strengths": ["A","B"], "concerns": ["C"], "interview_questions": ["Q1?","Q2?"]}}
]
"""
