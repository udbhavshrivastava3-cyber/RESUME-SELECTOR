"""Structured information extraction from resume text.

Rule: NEVER fabricate. If a field cannot be confidently found in the text,
it stays empty/None.
"""
import re

from app.ml.preprocessing import (
    DATE_RANGE_RE,
    EMAIL_RE,
    PHONE_RE,
    URL_RE,
    YEAR_RE,
    normalize_text,
    split_sections,
)
from app.services.skill_extractor import SkillExtractor

DEGREE_PATTERNS = [
    r"(?:Ph\.?D\.?|Doctor of Philosophy|DPhil)[^,\n;|]*(?:in\s+[A-Z][\w\s&]+)?",
    r"(?:M\.?S\.?|M\.?Sc\.?|Master of Science|M\.?Eng\.?|Master of Engineering|M\.?Tech\.?|Master of Technology|M\.?B\.?A\.?|Master of Business Administration|Master(?:'s)?(?: of [A-Z][\w\s]+)?)",
    r"(?:B\.?S\.?c?\.?|Bachelor of Science|B\.?E\.?|Bachelor of Engineering|B\.?Tech\.?|Bachelor of Technology|B\.?A\.?|Bachelor of Arts|B\.?B\.?A\.?|Bachelor(?:'s)?(?: of [A-Z][\w\s]+)?)",
    r"(?:Associate(?:'s)? Degree|Diploma)",
]
FIELD_RE = re.compile(
    r"(?:in|of)\s+([A-Z][A-Za-z&]+(?:\s+[A-Z][A-Za-z&]+){0,4})"
)
UNI_HINTS = [
    "university", "college", "institute", "school of", "polytechnic",
    "iit", "nit", "iiit", "mit", "state university", "national institute",
]

TITLES = [
    "Chief Executive Officer", "Chief Technology Officer", "Chief Information Officer",
    "Vice President", "Engineering Manager", "Product Manager", "Project Manager",
    "Technical Lead", "Tech Lead", "Team Lead", "Scrum Master",
    "Principal Engineer", "Staff Engineer", "Senior Software Engineer", "Software Engineer",
    "Senior Software Developer", "Software Developer", "Software Development Engineer",
    "Senior Full-Stack Engineer", "Full-Stack Engineer", "Full Stack Developer", "Full-Stack Developer",
    "Frontend Developer", "Frontend Engineer", "Backend Developer", "Backend Engineer",
    "Web Developer", "Mobile Developer", "Android Developer", "iOS Developer",
    "Data Scientist", "Senior Data Scientist", "Data Analyst", "Data Engineer",
    "Machine Learning Engineer", "ML Engineer", "NLP Engineer", "AI Engineer",
    "Machine Learning Researcher", "NLP Researcher", "Research Scientist", "Research Engineer",
    "DevOps Engineer", "Site Reliability Engineer", "SRE", "Cloud Engineer",
    "Infrastructure Engineer", "Platform Engineer", "Systems Engineer", "System Engineer",
    "QA Engineer", "Test Engineer", "Automation Engineer", "Security Engineer",
    "Database Administrator", "Solutions Architect", "Software Architect", "Cloud Architect",
    "Business Analyst", "Intern", "Internship", "Trainee", "Associate",
]
COMPANY_SUFFIXES = (
    "Inc", "Inc.", "LLC", "Ltd", "Ltd.", "Corp", "Corp.", "Corporation", "Company", "Co",
    "Technologies", "Technology", "Tech", "Solutions", "Systems", "Labs", "Software", "Group",
    "Partners", "Consulting", "Services", "Digital", "Works", "Media", "Studios", "AI",
)

ACTION_VERBS = (
    "Led", "Built", "Designed", "Developed", "Implemented", "Architected", "Launched",
    "Created", "Improved", "Reduced", "Increased", "Optimized", "Automated", "Migrated",
    "Delivered", "Managed", "Owned", "Scaled", "Shipped", "Introduced", "Drove", "Reduced",
)


class ResumeExtractor:
    def __init__(self):
        self.skill_extractor = SkillExtractor()

    def extract(self, raw_text: str) -> dict:
        """Return the full structured representation of a resume."""
        text = normalize_text(raw_text)
        sections = split_sections(text)
        lines = [ln.strip() for ln in text.split("\n") if ln.strip()]

        parsed = {
            "name": self._extract_name(lines),
            "email": self._extract_email(text),
            "phone": self._extract_phone(text),
            "location": self._extract_location(sections["header"]),
            "links": URL_RE.findall(text),
            "summary": self._extract_summary(sections),
            "skills": [],
            "programming_languages": [],
            "frameworks": [],
            "tools": [],
            "domains": [],
            "education": self._extract_education(sections["education"] or text),
            "experience": self._extract_experience(sections),
            "projects": self._extract_projects(sections),
            "certifications": self._extract_certifications(sections),
            "achievements": self._extract_achievements(sections),
            "job_titles": [],
            "companies": [],
            "years_of_experience": None,
        }

        skill_info = self.skill_extractor.extract_skills(text)
        parsed["skills"] = skill_info["skills"]
        parsed["programming_languages"] = skill_info["programming_languages"]
        parsed["frameworks"] = skill_info["frameworks"]
        parsed["tools"] = skill_info["tools"]
        parsed["domains"] = skill_info["domains"]

        titles, companies = self._extract_titles_companies(sections["experience"] or text)
        parsed["job_titles"] = titles
        parsed["companies"] = companies

        parsed["years_of_experience"] = self._estimate_years_experience(text, sections)
        return parsed

    # ------------------------------------------------------------------ basics
    @staticmethod
    def _extract_email(text: str) -> str:
        match = EMAIL_RE.search(text)
        return match.group(0) if match else ""

    @staticmethod
    def _extract_phone(text: str) -> str:
        # Prefer a phone that appears near the header (first 30 lines)
        head = "\n".join(text.split("\n")[:30])
        match = PHONE_RE.search(head)
        if match:
            candidate = match.group(0).strip()
            digits = re.sub(r"\D", "", candidate)
            if 9 <= len(digits) <= 14:
                return candidate
        match = PHONE_RE.search(text)
        if match:
            candidate = match.group(0).strip()
            digits = re.sub(r"\D", "", candidate)
            if 9 <= len(digits) <= 14:
                return candidate
        return ""

    @staticmethod
    def _extract_location(header: str) -> str:
        loc_re = re.compile(
            r"([A-Z][a-zA-Z.\-]+(?:\s[A-Z][a-zA-Z.\-]+){0,2}),\s*"
            r"([A-Z]{2}\b|[A-Z][a-z]+(?:\s[A-Z][a-z]+)?)"
        )
        for line in header.split("\n"):
            if EMAIL_RE.search(line) or PHONE_RE.search(line) or URL_RE.search(line):
                continue
            match = loc_re.search(line)
            if match:
                city, region = match.group(1), match.group(2)
                if city.lower() in {"summary", "profile", "objective"}:
                    continue
                return f"{city}, {region}"
        return ""

    @staticmethod
    def _extract_name(lines: list) -> str:
        """Header heuristics: first plausible human-name line, not contact info."""
        name_re = re.compile(r"^[A-Z][\w'’\-\.]+(?:\s[A-Z][\w'’\-\.]+){1,3}$")
        noise_words = {
            "resume", "curriculum", "vitae", "profile", "summary", "curriculum vitae",
        }
        for line in lines[:8]:
            cleaned = re.sub(r"[|•].*$", "", line).strip()
            low = cleaned.lower()
            if not cleaned or len(cleaned) > 48:
                continue
            if any(w in low for w in noise_words):
                continue
            if EMAIL_RE.search(cleaned) or PHONE_RE.search(cleaned) or URL_RE.search(cleaned):
                continue
            if re.search(r"\d", cleaned):
                continue
            if name_re.match(cleaned):
                return cleaned
        return ""

    def _extract_summary(self, sections: dict) -> str:
        raw = sections.get("summary") or ""
        if not raw:
            return ""
        text = re.sub(r"^(summary|objective|profile|about me|professional summary|career objective)\s*:?\s*",
                      "", raw, flags=re.IGNORECASE).strip()
        return text

    # --------------------------------------------------------------- education
    def _extract_education(self, text: str) -> list:
        results = []
        seen = set()
        for line in text.split("\n"):
            line = line.strip()
            if not line or len(line) > 220:
                continue
            degree = None
            for pat in DEGREE_PATTERNS:
                match = re.search(pat, line, flags=re.IGNORECASE)
                if match:
                    degree = self._canonical_degree(match.group(0))
                    break
            if not degree:
                continue
            university = self._extract_university(line)
            year_match = YEAR_RE.search(line)
            key = (degree, university, year_match.group(0) if year_match else "")
            if key in seen:
                continue
            seen.add(key)
            results.append({
                "degree": degree,
                "university": university,
                "year": year_match.group(0) if year_match else None,
                "raw": line[:200],
            })
        return results

    @staticmethod
    def _canonical_degree(raw: str) -> str:
        low = raw.lower()
        if re.match(r"^(ph\.?d|doctor|dphil)", low):
            return "Ph.D."
        if low.startswith(("m.s", "m.sc", "master")) or "master" in low:
            return "Master's"
        if low.startswith(("b.s", "b.sc", "b.e", "b.tech", "bachelor")) or "bachelor" in low:
            return "Bachelor's"
        if "associate" in low or "diploma" in low:
            return "Associate"
        return raw.strip()

    @staticmethod
    def _extract_university(line: str) -> str:
        lower = line.lower()
        best = ""
        # 1) "at <Name>" pattern
        at_match = re.search(r"\bat\s+([A-Z][\w&.\- ]{2,60})", line)
        if at_match and any(h in at_match.group(1).lower() for h in UNI_HINTS):
            best = at_match.group(1).strip()
        # 2) capitalized multi-word containing a hint
        if not best:
            candidates = re.findall(
                r"\b([A-Z][\w&]*(?:[\s,]+[A-Z][\w&]*){0,5})", line
            )
            best_score = 0
            for cand in candidates:
                cand = cand.strip(" ,.-")
                low = cand.lower()
                if len(cand) < 4 or len(cand) > 80:
                    continue
                score = sum(1 for h in UNI_HINTS if h in low)
                if score > best_score:
                    best, best_score = cand, score
        if not best:
            for hint in UNI_HINTS:
                idx = lower.find(hint)
                if idx >= 0:
                    frag = line[max(0, idx - 60): idx + len(hint) + 10]
                    words = re.findall(r"[A-Z][\w&]*", frag)
                    if words:
                        best = " ".join(words[-min(6, len(words)):])
                    break
        return best.strip(" ,.-") if best else ""

    # --------------------------------------------------------------- experience
    def _extract_experience(self, sections: dict) -> list:
        raw = sections.get("experience") or ""
        if not raw:
            return []
        entries = []
        lines = raw.split("\n")
        current = None
        for line in lines:
            stripped = line.strip()
            if not stripped:
                continue
            date_match = DATE_RANGE_RE.search(stripped)
            has_title = self._looks_like_title(stripped)
            if date_match and (has_title or len(entries) == 0 or current is None):
                # Start of a new role
                if current:
                    entries.append(current)
                title, company = self._split_title_company(stripped)
                current = {
                    "title": title or None,
                    "company": company or None,
                    "duration": date_match.group(0).strip(),
                    "raw": stripped[:200],
                }
            elif current is not None:
                # Possibly enrich title/company from following lines
                if not current["title"] and self._looks_like_title(stripped):
                    current["title"] = self._clean_title(stripped)
                elif not current["company"]:
                    comp = self._guess_company(stripped)
                    if comp:
                        current["company"] = comp
                current["raw"] = (current["raw"] + " " + stripped)[:300]
            elif has_title:
                current = {
                    "title": self._clean_title(stripped),
                    "company": self._guess_company(stripped),
                    "duration": None,
                    "raw": stripped[:200],
                }
        if current:
            entries.append(current)
        # Keep at most 10 most-plausible entries
        return entries[:10]

    @staticmethod
    def _looks_like_title(line: str) -> bool:
        clean = re.sub(r"[|•,].*$", "", line).strip()
        low = clean.lower()
        for title in TITLES:
            if title.lower() in low:
                return True
        return False

    @staticmethod
    def _clean_title(line: str) -> str:
        clean = re.sub(r"[|•].*$", "", line).strip()
        clean = DATE_RANGE_RE.sub("", clean).strip(" -,–")
        for title in sorted(TITLES, key=len, reverse=True):
            if title.lower() in clean.lower():
                return title
        return clean[:80]

    @staticmethod
    def _split_title_company(line: str) -> tuple:
        clean = re.sub(r"[|•].*$", "", line).strip()
        clean = DATE_RANGE_RE.sub("", clean).strip(" -,–")
        parts = re.split(r"\s+[–—-]\s+|\s+at\s+|,\s+", clean, maxsplit=1)
        title = part0 = parts[0].strip() if parts else ""
        company = parts[1].strip() if len(parts) > 1 else ""
        for t in sorted(TITLES, key=len, reverse=True):
            if t.lower() in title.lower():
                title = t
                break
        if not company:
            company = ResumeExtractor._guess_company(part0)
        return title[:80], company[:80]

    @staticmethod
    def _guess_company(line: str) -> str:
        clean = re.sub(r"[|•].*$", "", line).strip()
        clean = DATE_RANGE_RE.sub("", clean).strip(" -,–")
        if not clean or len(clean) > 80:
            return ""
        low = clean.lower()
        if any(t.lower() in low for t in TITLES):
            # Try splitting "Title, Company" or "Title - Company"
            parts = re.split(r"\s+[–—-]\s+|,\s+|\s+at\s+", clean, maxsplit=1)
            if len(parts) > 1:
                candidate = parts[1].strip()
                if candidate and not any(t.lower() in candidate.lower() for t in TITLES):
                    return candidate[:80]
            return ""
        for suffix in COMPANY_SUFFIXES:
            if re.search(rf"\b{re.escape(suffix)}\b\.?$", clean, flags=re.IGNORECASE):
                return clean
        return ""

    def _extract_titles_companies(self, text: str) -> tuple:
        titles, companies = [], []
        seen_t, seen_c = set(), set()
        for line in text.split("\n"):
            stripped = line.strip()
            if not stripped or len(stripped) > 160:
                continue
            if self._looks_like_title(stripped):
                title = self._clean_title(stripped)
                if title and title.lower() not in seen_t:
                    seen_t.add(title.lower())
                    titles.append(title)
            comp = self._guess_company(stripped)
            if comp and comp.lower() not in seen_c and not self._looks_like_title(comp):
                seen_c.add(comp.lower())
                companies.append(comp)
        return titles[:8], companies[:8]

    @staticmethod
    def _estimate_years_experience(text: str, sections: dict) -> float | None:
        # 1) explicit "X+ years (of) experience"
        explicit = re.search(
            r"(\d{1,2})\+?\s*(?:\+\s*)?years?\s*(?:of)?\s*(?:relevant\s*|professional\s*|hands-on\s*)?experience",
            text,
            re.IGNORECASE,
        )
        if explicit:
            return float(explicit.group(1))
        # 2) sum spans of dated roles in experience section
        raw = sections.get("experience") or ""
        if not raw:
            return None
        total_months = 0
        now = "present"
        for match in DATE_RANGE_RE.finditer(raw):
            start_str = match.group(1)
            end_str = match.group(2) or "Present"
            start = ResumeExtractor._date_to_months(start_str)
            end = ResumeExtractor._date_to_months(end_str)
            if start is None or end is None:
                continue
            if end < start:  # malformed; ignore
                continue
            total_months += end - start
        if total_months <= 0:
            return None
        return round(total_months / 12.0, 1)

    @staticmethod
    def _date_to_months(value: str) -> float | None:
        value = value.strip().lower()
        if value in {"present", "current", "now"}:
            import datetime

            now = datetime.datetime.now()
            return now.year * 12 + now.month
        month_map = {
            "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
            "jul": 7, "aug": 8, "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12,
        }
        month = 1
        year = None
        m = re.match(r"([a-z]+)", value)
        if m and m.group(1)[:3] in month_map:
            month = month_map[m.group(1)[:3]]
        y = re.search(r"(\d{4})", value)
        if y:
            year = int(y.group(1))
        if year is None:
            return None
        return year * 12 + month

    # ---------------------------------------------------------------- projects
    def _extract_projects(self, sections: dict) -> list:
        raw = sections.get("projects") or ""
        if not raw:
            return []
        projects = []
        for line in raw.split("\n"):
            stripped = line.strip()
            if not stripped or len(stripped) < 8:
                continue
            header = re.split(r"\s+[–—-]\s+|\s*[:：]\s*", stripped, maxsplit=1)
            name = header[0].strip()[:80]
            desc = header[1].strip()[:300] if len(header) > 1 else ""
            if name.lower() in {"projects", "project"} or len(name) < 3:
                continue
            if re.match(r"^(project|projectss?)\b", name, re.IGNORECASE) and not desc:
                continue
            projects.append({"name": name, "description": desc})
        return projects[:10]

    # ----------------------------------------------------------- certifications
    def _extract_certifications(self, sections: dict) -> list:
        raw = sections.get("certifications") or ""
        results = []
        if raw:
            for line in raw.split("\n"):
                stripped = line.strip(" -•*|")
                if not stripped or len(stripped) < 4:
                    continue
                if re.match(r"^certificat", stripped, re.IGNORECASE) and len(stripped) < 16:
                    continue
                results.append(stripped[:160])
        else:
            # Inline: look for known cert names anywhere
            inline = re.findall(
                r"(AWS\s+(?:Certified|Solutions)[^\n,;|]{0,60}|Certified\s+Kubernetes[^\n,;|]{0,60}"
                r"|Professional[^\n,;|]{0,40}Certification|Google Cloud Certified[^\n,;|]{0,60}"
                r"|Azure[^\n,;|]{0,50}Certified|CKA|CKAD|PMP|CSM|Six Sigma[^\n,;|]{0,30})",
                sections.get("header", "") + "\n" + sections.get("other", ""),
                re.IGNORECASE,
            )
            results = [m.strip() for m in inline[:8]]
        return results[:10]

    @staticmethod
    def _extract_achievements(sections: dict) -> list:
        raw = sections.get("achievements") or ""
        results = []
        if raw:
            for line in raw.split("\n"):
                stripped = line.strip(" -•*|")
                if stripped and len(stripped) > 6:
                    results.append(stripped[:200])
        else:
            for line in (sections.get("experience") or "").split("\n"):
                stripped = line.strip(" -•*|")
                if not stripped:
                    continue
                if re.match(rf"^({'|'.join(ACTION_VERBS)})\b", stripped) and re.search(r"\d", stripped):
                    results.append(stripped[:200])
                if len(results) >= 6:
                    break
        return results[:10]
