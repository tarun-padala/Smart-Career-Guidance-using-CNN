from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
import numpy as np
import os
from tempfile import TemporaryDirectory
from werkzeug.utils import secure_filename
import traceback
from tensorflow.keras.models import load_model
import joblib
from career_paths import career_paths, career_to_path
import PyPDF2
from docx import Document
import spacy
from werkzeug.utils import secure_filename
import traceback
import os
import tempfile

# Initialize spaCy
nlp = spacy.load('en_core_web_sm')

# Configure upload folder
UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx'}

if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here'  # Replace in production
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def extract_text_from_pdf(file_path):
    text = ""
    with open(file_path, 'rb') as file:
        reader = PyPDF2.PdfReader(file)
        for page in reader.pages:
            text += page.extract_text()
    return text

def extract_text_from_docx(file_path):
    doc = Document(file_path)
    text = ""
    for paragraph in doc.paragraphs:
        text += paragraph.text + "\n"
    return text

import re

def extract_section(text, headings):
    # headings: list of possible section headings (case-insensitive)
    pattern = r'(?i)^(?:' + '|'.join([re.escape(h) for h in headings]) + r')\s*[:\-\n]+'
    matches = list(re.finditer(pattern, text, re.MULTILINE))
    sections = {}
    for i, match in enumerate(matches):
        start = match.end()
        end = matches[i+1].start() if i+1 < len(matches) else len(text)
        heading = match.group(0).strip().lower()
        sections[heading] = text[start:end].strip()
    return sections

def analyze_resume(text, education_level, stream=None):
    # Whitelists must be defined before use
    SKILL_WHITELIST = {
        # Programming Languages
        'python', 'java', 'c++', 'c#', 'javascript', 'html', 'css', 'sql', 'r', 'sas', 'matlab',
        # Web & App Development
        'full stack development', 'frontend development', 'backend development',
        'react', 'angular', 'node.js', 'spring boot', 'flask', 'django',
        'web development', 'mobile development', 'android development', 'ios development',
        # Cloud & DevOps
        'aws', 'azure', 'gcp', 'cloud computing', 'devops', 'docker', 'kubernetes',
        'jenkins', 'git', 'maven', 'ci/cd', 'microservices',
        # Data, BI & Analytics
        'data science', 'data analysis', 'machine learning', 'deep learning',
        'big data', 'statistics', 'sql server', 'oracle', 'sap', 'power bi', 'tableau',
        'excel', 'advanced excel', 'power query', 'data visualization',
        # CRM, ERP & Tools
        'salesforce', 'salesforce admin', 'salesforce developer', 'servicenow',
        'servicenow developer', 'pega', 'pega developer', 'pega system engineer',
        'sap fico', 'tally', 'zoho', 'quickbooks',
        # CS Concepts
        'object oriented programming', 'oops through java', 'data structures',
        'algorithms', 'software engineering', 'agile methodology', 'scrum',
        'version control', 'test driven development', 'system design',
        # Cybersecurity
        'networking', 'cybersecurity', 'ethical hacking', 'penetration testing',
        'information security', 'linux security', 'cloud security',
        # Mobile & OS
        'android', 'ios', 'flutter', 'react native', 'linux', 'unix', 'windows',
        # Soft Skills
        'communication', 'leadership', 'teamwork', 'public speaking',
        'critical thinking', 'problem solving', 'time management',
        'customer service', 'emotional intelligence', 'negotiation',
        # Business & Professional
        'project management', 'marketing', 'digital marketing',
        'sales', 'finance', 'accounting', 'teaching', 'research',
        'writing', 'business strategy', 'entrepreneurship',
        # Healthcare & Pharma
        'clinical research', 'pharmacovigilance', 'regulatory affairs',
        'healthcare analytics', 'medical writing', 'medical coding',
        # Design & Creativity
        'graphic design', 'ui/ux design', 'photoshop', 'illustrator',
        'figma', 'canva', 'autocad', 'adobe xd', 'digital illustration',
        # General & Interdisciplinary
        'problem solving', 'aptitude', 'logical reasoning', 'content writing',
        'content creation', 'freelancing', 'linkedin optimization',
        'resume writing', 'interview preparation', 'ms word', 'powerpoint',
        'video editing', 'youtube marketing'
    }
    CERTIFICATION_WHITELIST = {
        # Technical Certifications
        'aws certified cloud practitioner',
        'aws certified solutions architect',
        'aws cloud virtual internship',
        'azure fundamentals',
        'google cloud digital leader',
        'oracle certified associate',
        'microsoft certified: azure fundamentals',
        'salesforce admin certification',
        'salesforce developer certification',
        'salesforce advanced admin',
        'servicenow system administrator',
        'servicenow developer',
        'pega system architect certification',
        'pega senior system architect certification',
        'docker essentials',
        'kubernetes for developers',
        'devops foundation certification',
        'full stack web development certification',
        'python for everybody (coursera)',
        'programming in java (nptel)',
        'data structures and algorithms (nptel)',
        'cs50: introduction to computer science (harvard)',
        'microservices with spring boot',
        'object oriented programming in java',
        # Data Science & Analytics
        'data science professional certificate (ibm)',
        'google data analytics certificate',
        'machine learning by andrew ng (coursera)',
        'excel to mysql: data analytics',
        'statistics for data science',
        'data analysis with python',
        'tableau desktop specialist',
        'power bi data analyst associate',
        # Cybersecurity
        'introduction to cybersecurity (cisco)',
        'cybersecurity essentials',
        'certified ethical hacker (ceh)',
        'comptia security+',
        # Business & Management
        'project management professional (pmp)',
        'six sigma yellow belt',
        'mba essentials (london business school)',
        'entrepreneurship essentials (harvard)',
        'financial markets by yale (coursera)',
        'digital marketing certification (google)',
        'basics of accounting (nptel)',
        'tally erp 9 certification',
        'gst practitioner certification',
        # Communication & Soft Skills
        'step test (communication)',
        'english communication skills (nptel)',
        'public speaking certification',
        'business communication (tcs ion)',
        'communication skills for professionals',
        'emotional intelligence and leadership',
        'teamwork and collaboration fundamentals',
        # Design & Creativity
        'graphic design basics (coursera)',
        'photoshop fundamentals',
        'illustrator creative certification',
        'canva design school certificate',
        'ux design certification (google)',
        'digital illustration with procreate',
        # Healthcare / Pharma
        'pharmaceutical marketing certification',
        'clinical research certification (coursera)',
        'medical coding certification',
        'basics of pharmacovigilance',
        'drug safety associate training',
        'healthcare data analytics',
        'regulatory affairs certification',
        'ai in healthcare (coursera)',
        # General / Interdisciplinary
        'linkedin learning skill badge',
        'tcs ion career edge',
        'nasscom future skills certification',
        'cognitive and aptitude skills certification (tcs ion)',
        'accenture virtual internship (forage)',
        'deloitte virtual internship (forage)',
        'microsoft ai classroom series',
        'freelancing 101',
        'content writing fundamentals',
        'content creation for youtube'
    }
    # Process the text with spaCy
    doc = nlp(text)

    # Section heading definitions
    skill_headings = [
        'skills', 'technical skills', 'key skills', 'core competencies', 'areas of expertise', 'strengths'
    ]
    cert_headings = [
        'certifications', 'certificates', 'professional certifications', 'licenses', 'certification'
    ]
    exp_headings = [
        'experience', 'work experience', 'professional experience', 'employment history', 'career summary', 'internships'
    ]

    # Extract sections
    sections = extract_section(text, skill_headings + cert_headings + exp_headings)

    # --- Skills Extraction ---
    skills = set()
    # Only extract from skills section if present
    found_section = False
    for heading in skill_headings:
        section = next((v for k, v in sections.items() if heading in k), None)
        if section:
            found_section = True
            for line in section.split('\n'):
                line = line.strip('-•*\u2022 ').strip()
                if not line or len(line.split()) > 8 or len(line) > 40:
                    continue
                # Skip section headings
                line_clean = line.lower().replace(':','').replace('-','').replace('*','').replace('•','').replace('.','').strip()
                if line_clean in [h.lower() for h in skill_headings + cert_headings + exp_headings]:
                    continue
                if any(h in line.lower() for h in skill_headings + cert_headings + exp_headings):
                    continue  # skip headers inside section
                line_lower = line.lower()
                for keyword in SKILL_WHITELIST:
                    if keyword in line_lower:
                        skills.add(line)
                        break
    # Fallback: strict filtering from whole text
    if not found_section:
        for line in text.split('\n'):
            line = line.strip('-•*\u2022 ').strip()
            if not line or len(line.split()) > 8 or len(line) > 40:
                continue
            # Skip section headings
            line_clean = line.lower().replace(':','').replace('-','').replace('*','').replace('•','').replace('.','').strip()
            if line_clean in [h.lower() for h in skill_headings + cert_headings + exp_headings]:
                continue
            if any(h in line.lower() for h in skill_headings + cert_headings + exp_headings):
                continue
            line_lower = line.lower()
            for keyword in SKILL_WHITELIST:
                if keyword in line_lower:
                    skills.add(line)
                    break

    # --- Certifications Extraction ---
    CERTIFICATION_WHITELIST = {
        # ... (keep your full certification whitelist here)
    }
    certifications = set()
    found_cert_section = False
    for heading in cert_headings:
        section = next((v for k, v in sections.items() if heading in k), None)
        if section:
            found_cert_section = True
            for line in section.split('\n'):
                line = line.strip('-•*\u2022 ').strip()
                if not line or len(line.split()) > 12 or len(line) > 60:
                    continue
                # Skip section headings
                line_clean = line.lower().replace(':','').replace('-','').replace('*','').replace('•','').replace('.','').strip()
                if line_clean in [h.lower() for h in skill_headings + cert_headings + exp_headings]:
                    continue
                if any(h in line.lower() for h in skill_headings + cert_headings + exp_headings):
                    continue
                line_lower = line.lower()
                for keyword in CERTIFICATION_WHITELIST:
                    if keyword in line_lower:
                        certifications.add(line)
                        break
    # Fallback: strict filtering from whole text
    if not found_cert_section:
        cert_pattern = re.compile(r'(certified|certification|certificate)\s*(in|of|for)?\s*([\w\s\-\(\)]+)', re.IGNORECASE)
        for match in cert_pattern.finditer(text):
            cert_text = match.group(0).strip()
            cert_text_lower = cert_text.lower()
            if len(cert_text.split()) > 12 or len(cert_text) > 60:
                continue
            for valid_cert in CERTIFICATION_WHITELIST:
                if valid_cert in cert_text_lower:
                    certifications.add(cert_text)
                    break

    # --- Experience Extraction ---
    experience = []
    education_keywords = ['school', 'college', 'university', 'education', 'b.tech', 'ssc', 'intermediate']
    found_exp_section = False
    for heading in exp_headings:
        section = next((v for k, v in sections.items() if heading in k), None)
        if section:
            found_exp_section = True
            for line in section.split('\n'):
                line = line.strip('-•*\u2022 ').strip()
                if not line:
                    continue
                # Ignore lines that mention education
                if any(kw in line.lower() for kw in education_keywords):
                    continue
                # Try to extract job title/company/duration
                job_title_pattern = re.compile(r'([A-Za-z\s]+)\s+at\s+([A-Za-z0-9\s.&]+)', re.I)
                duration_pattern = re.compile(r'(\b\d{4}\b.*?\b\d{4}\b|\b\d{4}\b.*?present|jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)', re.I)
                job_match = job_title_pattern.search(line)
                duration_match = duration_pattern.search(line)
                if job_match:
                    title = job_match.group(1).strip()
                    company = job_match.group(2).strip()
                    duration = duration_match.group(0).strip() if duration_match else ''
                    experience.append(f"{title} at {company} {duration}")
                elif duration_match:
                    experience.append(line.strip())
                else:
                    experience.append(line.strip())
    # Fallback: previous experience extraction, but ignore education lines
    if not found_exp_section:
        exp_section = re.findall(r'(?i)(?:work|professional)?\s*experience[\s\S]{0,500}', text)
        exp_lines = []
        if exp_section:
            exp_lines = exp_section[0].split('\n')
        else:
            exp_lines = [line for line in text.split('\n') if re.search(r'\b(\d{4}|present|at)\b', line, re.I)]
        job_title_pattern = re.compile(r'([A-Za-z\s]+)\s+at\s+([A-Za-z0-9\s.&]+)', re.I)
        duration_pattern = re.compile(r'(\b\d{4}\b.*?\b\d{4}\b|\b\d{4}\b.*?present|jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)', re.I)
        for line in exp_lines:
            if any(kw in line.lower() for kw in education_keywords):
                continue
            job_match = job_title_pattern.search(line)
            duration_match = duration_pattern.search(line)
            if job_match:
                title = job_match.group(1).strip()
                company = job_match.group(2).strip()
                duration = duration_match.group(0).strip() if duration_match else ''
                experience.append(f"{title} at {company} {duration}")
            elif duration_match:
                experience.append(line.strip())

    # Strictly extract ONLY from SKILLS and CERTIFICATIONS sections
    # (No fallback to whitelists or whole text)
    # Section heading detection
    skill_headings = ["skills", "technical skills", "core skills", "key skills"]
    cert_headings = ["certifications", "certification", "certificates", "licenses"]

    # List of all possible section headings
    ALL_SECTION_HEADINGS = [
        "skills", "technical skills", "core skills", "key skills",
        "certifications", "certification", "certificates", "licenses",
        "projects", "project", "experience", "declaration", "education"
    ]

    # Helper to robustly extract section lines
    def extract_section_lines(text, headings, mode='skills'):
        lines = text.splitlines()
        section_lines = []
        in_section = False
        for line in lines:
            line_strip = line.strip().lower().replace(':','').replace('-','').replace('*','').replace('•','')
            if any(h == line_strip for h in [h.lower() for h in headings]):
                in_section = True
                continue
            # Stop if another known section heading is found
            if in_section and any(h == line_strip for h in [h.lower() for h in ALL_SECTION_HEADINGS]):
                break
            if in_section:
                # Only add lines that are not empty and not headers
                if not line.strip():
                    continue
                # Filter: skip lines that are too long, look like sentences, or are known non-skill/cert lines
                if mode == 'skills':
                    if len(line.split()) > 8 or line.endswith('.') or line.isupper() or 'project' in line_strip or 'experience' in line_strip or 'declaration' in line_strip:
                        continue
                if mode == 'certs':
                    if len(line.split()) > 12 or line.isupper() or 'declare' in line_strip or 'declaration' in line_strip or 'project' in line_strip or 'experience' in line_strip:
                        continue
                section_lines.append(line.strip(' -•*\u2022').strip())
        return section_lines

    # Extract strictly from sections
    skills = set(extract_section_lines(text, skill_headings, mode='skills'))
    certifications = set(extract_section_lines(text, cert_headings, mode='certs'))

    # --- Recommendation Logic ---
    recommended_paths = []
    lower_skills = [s.lower() for s in skills]
    lower_certs = [c.lower() for c in certifications]
    degree_str = (education_level or '').lower() + ' ' + (stream or '').lower()

    # Add modern IT/software/cloud/CRM/ERP/analyst roles based on skills
    PATH_SKILL_MAP = [
        (['cloud', 'aws', 'azure', 'gcp', 'cloud computing', 'devops', 'docker', 'kubernetes'], 'Cloud Engineer'),
        (['crm', 'erp', 'sap', 'oracle', 'dynamics', 'salesforce'], 'CRM / ERP Specialist'),
        (['it analyst', 'business analyst', 'data analyst', 'analytics', 'sql', 'excel', 'power bi', 'tableau'], 'IT Analyst / Data Analyst'),
        (['software engineer', 'software developer', 'java', 'python', 'c++', 'c#', 'spring boot', 'flask', 'django'], 'Software Engineer / Developer'),
        (['full stack', 'full stack development', 'frontend', 'frontend developer', 'backend', 'backend developer', 'react', 'angular', 'node.js'], 'Full Stack / Frontend / Backend Developer'),
    ]
    for keywords, title in PATH_SKILL_MAP:
        if any(kw in ' '.join(lower_skills) for kw in keywords):
            if title not in recommended_paths:
                recommended_paths.append(title)

    # Course recommendation mapping
    COURSE_RECOMMENDATIONS = [
        # Engineering/IT
        {
            "stream": "b.tech",
            "skills": ["python", "sql", "html", "css"],
            "course": "Full Stack Web Development",
            "duration": "6-12 months",
            "required_skills": "Python, SQL, HTML, CSS",
            "benefit": "Improves employability and career growth in your domain."
        },
        # Commerce/Management
        {
            "stream": "b.com",
            "skills": ["accounting", "excel", "tally", "gst", "finance", "numerical ability"],
            "course": "M.Com",
            "duration": "2 years",
            "required_skills": "Accounting, Excel, Numerical Ability",
            "benefit": "Advanced knowledge for finance, auditing, and academia."
        },
        {
            "stream": "b.com",
            "skills": ["accounting", "excel", "finance", "marketing", "hr", "numerical ability"],
            "course": "MBA (Finance, Marketing, HR)",
            "duration": "2 years",
            "required_skills": "Finance, Marketing, HR, Analytical Skills",
            "benefit": "Management roles in business, finance, and HR."
        },
        {
            "stream": "b.com",
            "skills": ["accounting", "excel", "ca", "cma", "cs", "finance", "numerical ability"],
            "course": "CA / CMA / CS",
            "duration": "3-5 years",
            "required_skills": "Accounting, Law, Finance, Analytical Skills",
            "benefit": "Professional certification for high-level finance and audit roles."
        },
        {
            "stream": "b.com",
            "skills": ["tally", "gst", "accounting", "excel"],
            "course": "Tally / GST / Accounting Tools",
            "duration": "6-12 months",
            "required_skills": "Tally, GST, Accounting, Excel",
            "benefit": "Practical skills for accounting jobs and SME finance roles."
        },
        # Management/Business
        {
            "stream": "bba",
            "skills": ["management", "marketing", "hr", "finance", "business analytics"],
            "course": "MBA (Finance, Marketing, HR)",
            "duration": "2 years",
            "required_skills": "Finance, Marketing, HR, Analytical Skills",
            "benefit": "Management roles in business, finance, and HR."
        },
        {
            "stream": "bms",
            "skills": ["management", "marketing", "hr", "finance", "business analytics"],
            "course": "MBA (Finance, Marketing, HR)",
            "duration": "2 years",
            "required_skills": "Finance, Marketing, HR, Analytical Skills",
            "benefit": "Management roles in business, finance, and HR."
        },
        {
            "stream": "bba",
            "skills": ["accounting", "excel", "finance", "numerical ability"],
            "course": "M.Com",
            "duration": "2 years",
            "required_skills": "Accounting, Excel, Numerical Ability",
            "benefit": "Advanced knowledge for finance, auditing, and academia."
        },
        # Add more as needed for other commerce/management streams
        {
            "stream": "b.tech",
            "skills": ["data science", "machine learning"],
            "course": "Data Science & Machine Learning",
            "duration": "6-10 months",
            "required_skills": "Python, Data Science, Machine Learning",
            "benefit": "Opens opportunities in analytics and AI roles."
        },
        {
            "stream": "b.tech",
            "skills": ["aws", "cloud", "devops", "docker"],
            "course": "Cloud & DevOps Engineering",
            "duration": "4-8 months",
            "required_skills": "AWS, Cloud, DevOps, Docker",
            "benefit": "Prepares for modern cloud and infrastructure roles."
        },
        # Add more mappings as needed
        {
            "stream": "b.tech",
            "skills": ["python", "sql", "html", "css"],
            "course": "Full Stack Web Development",
            "duration": "6-12 months",
            "required_skills": "Python, SQL, HTML, CSS",
            "benefit": "Improves employability and career growth in your domain."
        }
    ]

    # Software/IT
    if any(x in lower_skills for x in ['python', 'java', 'c', 'c++', 'html', 'css', 'sql', 'oops', 'web development', 'django', 'flask', 'spring boot', 'node.js', 'react', 'angular']):
        recommended_paths.append('Software Developer / Engineer')
    if any(x in lower_skills for x in ['data science', 'data analysis', 'machine learning', 'deep learning', 'ai', 'analytics']):
        recommended_paths.append('Data Scientist / Analyst')
    if any(x in lower_skills for x in ['cloud', 'aws', 'azure', 'gcp', 'devops', 'docker', 'kubernetes']):
        recommended_paths.append('Cloud / DevOps Engineer')
    if any(x in lower_skills for x in ['salesforce', 'servicenow', 'pega', 'sap', 'oracle']):
        recommended_paths.append('CRM / ERP Specialist')
    if any(x in lower_skills for x in ['cybersecurity', 'ethical hacking', 'security', 'penetration testing']):
        recommended_paths.append('Cybersecurity Specialist')
    if any(x in lower_skills for x in ['ui/ux', 'graphic design', 'photoshop', 'illustrator', 'figma', 'canva']):
        recommended_paths.append('UI/UX Designer / Graphic Designer')
    # Certifications
    if any('aws' in c or 'cloud' in c for c in lower_certs):
        recommended_paths.append('Cloud Engineer')
    if any('data science' in c or 'machine learning' in c for c in lower_certs):
        recommended_paths.append('Data Scientist / Analyst')
    if any('salesforce' in c or 'servicenow' in c or 'pega' in c for c in lower_certs):
        recommended_paths.append('CRM / ERP Specialist')
    # Degree/Stream
    if 'b.tech' in degree_str or 'computer science' in degree_str:
        recommended_paths.append('IT Analyst / Software Engineer')
    # Remove duplicates
    recommended_paths = list(dict.fromkeys(recommended_paths))
    if not recommended_paths:
        recommended_paths.append('No specific career paths recommended based on the resume.')

    # --- Detailed Course Recommendations ---
    recommended_courses = []
    for course in COURSE_RECOMMENDATIONS:
        if course["stream"] in degree_str:
            if any(skill in lower_skills for skill in course["skills"]):
                recommended_courses.append({
                    "course": course["course"],
                    "duration": course["duration"],
                    "required_skills": course["required_skills"],
                    "benefit": course["benefit"]
                })
    # Add general higher education/exam recommendations for every resume (if not already present)
    general_courses = [
        {
            "course": "M.Tech / ME",
            "duration": "2 years",
            "required_skills": "Technical, Analytical",
            "benefit": "Research, Global Tech Jobs"
        },
        {
            "course": "MBA (Tech Management)",
            "duration": "2 years",
            "required_skills": "Technical, Analytical, Managerial",
            "benefit": "Leadership, Tech Management Roles"
        },
        {
            "course": "AI / ML / Data Science / IoT",
            "duration": "6-24 months",
            "required_skills": "Python, Data Science, Machine Learning, IoT",
            "benefit": "Emerging Tech, High Demand Roles"
        },
        {
            "course": "GATE / GRE / UPSC / PSU Prep",
            "duration": "6-18 months",
            "required_skills": "Technical, Quantitative, Reasoning",
            "benefit": "Higher Studies, Government & PSU Jobs"
        }
    ]
    # Only add if not already present
    existing_titles = {c["course"] for c in recommended_courses}
    for gc in general_courses:
        if gc["course"] not in existing_titles:
            recommended_courses.append(gc)

    return list(skills), list(certifications), experience, recommended_paths, recommended_courses

    # Extract relevant skills only (from a whitelist)
    SKILL_WHITELIST = {
        # Programming Languages
        'python', 'java', 'c++', 'c#', 'javascript', 'html', 'css', 'sql', 'r', 'sas', 'matlab',

        # Web & App Development
        'full stack development', 'frontend development', 'backend development',
        'react', 'angular', 'node.js', 'spring boot', 'flask', 'django',
        'web development', 'mobile development', 'android development', 'ios development',

        # Cloud & DevOps
        'aws', 'azure', 'gcp', 'cloud computing', 'devops', 'docker', 'kubernetes',
        'jenkins', 'git', 'maven', 'ci/cd', 'microservices',

        # Data, BI & Analytics
        'data science', 'data analysis', 'machine learning', 'deep learning',
        'big data', 'statistics', 'sql server', 'oracle', 'sap', 'power bi', 'tableau',
        'excel', 'advanced excel', 'power query', 'data visualization',

        # CRM, ERP & Tools
        'salesforce', 'salesforce admin', 'salesforce developer', 'servicenow',
        'servicenow developer', 'pega', 'pega developer', 'pega system engineer',
        'sap fico', 'tally', 'zoho', 'quickbooks',

        # CS Concepts
        'object oriented programming', 'oops through java', 'data structures',
        'algorithms', 'software engineering', 'agile methodology', 'scrum',
        'version control', 'test driven development', 'system design',

        # Cybersecurity
        'networking', 'cybersecurity', 'ethical hacking', 'penetration testing',
        'information security', 'linux security', 'cloud security',

        # Mobile & OS
        'android', 'ios', 'flutter', 'react native', 'linux', 'unix', 'windows',

        # Soft Skills
        'communication', 'leadership', 'teamwork', 'public speaking',
        'critical thinking', 'problem solving', 'time management',
        'customer service', 'emotional intelligence', 'negotiation',

        # Business & Professional
        'project management', 'marketing', 'digital marketing',
        'sales', 'finance', 'accounting', 'teaching', 'research',
        'writing', 'business strategy', 'entrepreneurship',

        # Healthcare & Pharma
        'clinical research', 'pharmacovigilance', 'regulatory affairs',
        'healthcare analytics', 'medical writing', 'medical coding',

        # Design & Creativity
        'graphic design', 'ui/ux design', 'photoshop', 'illustrator',
        'figma', 'canva', 'autocad', 'adobe xd', 'digital illustration',

        # General & Interdisciplinary
        'problem solving', 'aptitude', 'logical reasoning', 'content writing',
        'content creation', 'freelancing', 'linkedin optimization',
        'resume writing', 'interview preparation', 'ms word', 'powerpoint',
        'video editing', 'youtube marketing'
    }
    skills = set()
    # Flexible skill extraction: substring/keyword match
    for chunk in doc.noun_chunks:
        chunk_text = chunk.text.strip()
        chunk_text_lower = chunk_text.lower()
        for keyword in SKILL_WHITELIST:
            if keyword in chunk_text_lower:
                skills.add(chunk_text)
                break
    for ent in doc.ents:
        ent_text = ent.text.strip()
        ent_text_lower = ent_text.lower()
        for keyword in SKILL_WHITELIST:
            if keyword in ent_text_lower:
                skills.add(ent_text)
                break
    # Also extract from lines like 'Skills: ...' or 'Technical Skills: ...'
    skill_lines = re.findall(r'(skills|technical skills)\s*[:\-]?\s*([\w\s,]+)', text, re.IGNORECASE)
    for _, skill_list in skill_lines:
        for skill in skill_list.split(','):
            skill = skill.strip()
            skill_lower = skill.lower()
            for keyword in SKILL_WHITELIST:
                if keyword in skill_lower:
                    skills.add(skill)
                    break

    # Certification whitelist for filtering
    # (CERTIFICATION_WHITELIST already defined at top of function)
        'aws certified cloud practitioner',
        'aws certified solutions architect',
        'aws cloud virtual internship',
        'azure fundamentals',
        'google cloud digital leader',
        'oracle certified associate',
        'microsoft certified: azure fundamentals',
        'salesforce admin certification',
        'salesforce developer certification',
        'salesforce advanced admin',
        'servicenow system administrator',
        'servicenow developer',
        'pega system architect certification',
        'pega senior system architect certification',
        'docker essentials',
        'kubernetes for developers',
        'devops foundation certification',
        'full stack web development certification',
        'python for everybody (coursera)',
        'programming in java (nptel)',
        'data structures and algorithms (nptel)',
        'cs50: introduction to computer science (harvard)',
        'microservices with spring boot',
        'object oriented programming in java',
        # Data Science & Analytics
        'data science professional certificate (ibm)',
        'google data analytics certificate',
        'machine learning by andrew ng (coursera)',
        'excel to mysql: data analytics',
        'statistics for data science',
        'data analysis with python',
        'tableau desktop specialist',
        'power bi data analyst associate',
        # Cybersecurity
        'introduction to cybersecurity (cisco)',
        'cybersecurity essentials',
        'certified ethical hacker (ceh)',
        'comptia security+',
        # Business & Management
        'project management professional (pmp)',
        'six sigma yellow belt',
        'mba essentials (london business school)',
        'entrepreneurship essentials (harvard)',
        'financial markets by yale (coursera)',
        'digital marketing certification (google)',
        'basics of accounting (nptel)',
        'tally erp 9 certification',
        'gst practitioner certification',
        # Communication & Soft Skills
        'step test (communication)',
        'english communication skills (nptel)',
        'public speaking certification',
        'business communication (tcs ion)',
        'communication skills for professionals',
        'emotional intelligence and leadership',
        'teamwork and collaboration fundamentals',
        # Design & Creativity
        'graphic design basics (coursera)',
        'photoshop fundamentals',
        'illustrator creative certification',
        'canva design school certificate',
        'ux design certification (google)',
        'digital illustration with procreate',
        # Healthcare / Pharma
        'pharmaceutical marketing certification',
        'clinical research certification (coursera)',
        'medical coding certification',
        'basics of pharmacovigilance',
        'drug safety associate training',
        'healthcare data analytics',
        'regulatory affairs certification',
        'ai in healthcare (coursera)',
        # General / Interdisciplinary
        'linkedin learning skill badge',
        'tcs ion career edge',
        'nasscom future skills certification',
        'cognitive and aptitude skills certification (tcs ion)',
        'accenture virtual internship (forage)',
        'deloitte virtual internship (forage)',
        'microsoft ai classroom series',
        'freelancing 101',
        'content writing fundamentals',
        'content creation for youtube'
    # Extract certifications (simple pattern-based)
    cert_pattern = re.compile(r'(certified|certification|certificate)\s*(in|of|for)?\s*([\w\s\-\(\)]+)', re.IGNORECASE)
    certifications = set()
    for match in cert_pattern.finditer(text):
        cert_text = match.group(0).strip()
        cert_text_lower = cert_text.lower()
        # Flexible: add if any whitelist keyword is a substring
        for valid_cert in CERTIFICATION_WHITELIST:
            if valid_cert in cert_text_lower:
                certifications.add(cert_text)
                break

    # Extract experience (basic)
    experience = []
    # Look for lines/blocks with 'Experience', job titles, and durations
    exp_section = re.findall(r'(?i)(?:work|professional)?\s*experience[\s\S]{0,500}', text)
    exp_lines = []
    if exp_section:
        exp_lines = exp_section[0].split('\n')
    else:
        # fallback: look for lines containing years or 'at'
        exp_lines = [line for line in text.split('\n') if re.search(r'\b(\d{4}|present|at)\b', line, re.I)]
    job_title_pattern = re.compile(r'([A-Za-z\s]+)\s+at\s+([A-Za-z0-9\s.&]+)', re.I)
    duration_pattern = re.compile(r'(\b\d{4}\b.*?\b\d{4}\b|\b\d{4}\b.*?present|jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)', re.I)
    for line in exp_lines:
        job_match = job_title_pattern.search(line)
        duration_match = duration_pattern.search(line)
        if job_match:
            title = job_match.group(1).strip()
            company = job_match.group(2).strip()
            duration = duration_match.group(0).strip() if duration_match else ''
            experience.append(f"{title} at {company} {duration}")
        elif duration_match:
            experience.append(line.strip())
    
    # Define keywords for different fields
    tech_keywords = {'programming', 'software', 'computer', 'web', 'coding', 'developer'}
    science_keywords = {'physics', 'chemistry', 'biology', 'laboratory', 'research', 'experiment'}
    commerce_keywords = {'accounts', 'business', 'finance', 'marketing', 'economics'}
    arts_keywords = {'design', 'writing', 'creative', 'art', 'media', 'communication'}
    
    # Count keyword matches
    text_lower = text.lower()
    tech_score = sum(1 for word in tech_keywords if word in text_lower)
    science_score = sum(1 for word in science_keywords if word in text_lower)
    commerce_score = sum(1 for word in commerce_keywords if word in text_lower)
    arts_score = sum(1 for word in arts_keywords if word in text_lower)
    
    # Get recommended paths based on education level and scores
    recommended_paths = []
    
    if education_level == '10th':
        paths = career_paths["After 10th (S.S.C)"]
        for category, options in paths.items():
            if isinstance(options, list):
                match_score = 0
                if category == "Engineering Diploma" and tech_score > 0:
                    match_score = min(tech_score * 20, 100)
                elif category == "Medical Field" and science_score > 0:
                    match_score = min(science_score * 20, 100)
                
                if match_score > 0:
                    recommended_paths.append({
                        'title': category,
                        'description': f"Based on your interests in {category.lower()}",
                        'requirements': options[:3],  # Show top 3 options
                        'match_score': match_score
                    })
    
    else:  # 12th
        paths = []
        job_paths = []
        match_score = 0
        if stream == 'Science':
            if tech_score > science_score:
                paths = career_paths["After 12th (H.S.C)"]["Science"]["With PCM"]
                job_paths = career_paths["After 12th (H.S.C)"]["Science"]["Jobs"]["PCM Jobs"]
            else:
                paths = career_paths["After 12th (H.S.C)"]["Science"]["With PCB"]
                job_paths = career_paths["After 12th (H.S.C)"]["Science"]["Jobs"]["PCB Jobs"]
            match_score = min((tech_score + science_score) * 15, 100)
        elif stream == 'Commerce':
            paths = career_paths["After 12th (H.S.C)"]["Commerce"]["Courses"]
            job_paths = career_paths["After 12th (H.S.C)"]["Commerce"]["Jobs"]
            match_score = min(commerce_score * 20, 100)
        elif stream == 'Arts':
            paths = career_paths["After 12th (H.S.C)"]["Arts"]["Courses"]
            job_paths = career_paths["After 12th (H.S.C)"]["Arts"]["Jobs"]
            match_score = min(arts_score * 20, 100)
        # Now it's always safe to use these variables
        if paths:
            recommended_paths.append({
                'title': f'Recommended {stream} Courses',
                'description': f"Based on your {stream.lower()} background and interests",
                'requirements': paths[:3],  # Show top 3 options
                'match_score': match_score
            })
        if job_paths:
            recommended_paths.append({
                'title': f'Immediate Job Opportunities',
                'description': "Jobs you can apply for right after 12th",
                'requirements': job_paths[:3],  # Show top 3 options
                'match_score': match_score * 0.8  # Slightly lower score for immediate jobs
            })
        # Add diploma options if relevant
        diplomas_section = career_paths["After 12th (H.S.C)"].get("Diplomas (Open to All Streams)")
        if diplomas_section and "Courses" in diplomas_section:
            diploma_paths = diplomas_section["Courses"]
            recommended_paths.append({
                'title': 'Diploma Options',
                'description': "Short-term courses to enhance your skills",
                'requirements': diploma_paths[:3],
                'match_score': 70  # Default score for diploma options
            })
    
    # Do NOT add fallback recommendations. If no match, return empty recommended_paths.
    return list(skills), list(certifications), experience, recommended_paths
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///users.db'
db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# ----------------------------
# Load CNN Model
# ----------------------------
cnn_model = None
model_path = r"C:\Users\JASMIN\project\cnn_model.h5"

try:
    cnn_model = load_model(model_path)
    print("✅ CNN model loaded successfully.")
except Exception as e:
    print("❌ Failed to load CNN model:")
    traceback.print_exc()
    cnn_model = None

# ----------------------------
# Load Scaler
# ----------------------------
scaler = None
scaler_path = r"C:\Users\JASMIN\project\scaler.pkl"

try:
    scaler = joblib.load(scaler_path)
    print("✅ Scaler loaded successfully.")
except Exception as e:
    print("❌ Failed to load scaler:")
    traceback.print_exc()
    scaler = None

# ----------------------------
# Career Mapping
# ----------------------------
career_map = {
    0: 'Lawyer', 1: 'Doctor', 2: 'Government Officer', 3: 'Artist', 4: 'Unknown',
    5: 'Software Engineer', 6: 'Teacher', 7: 'Business Owner', 8: 'Scientist',
    9: 'Banker', 10: 'Writer', 11: 'Accountant', 12: 'Designer',
    13: 'Construction Engineer', 14: 'Game Developer', 15: 'Stock Investor',
    16: 'Real Estate Developer'
}

# ----------------------------
# User Model
# ----------------------------
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(120), nullable=False)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ----------------------------
# Routes
# ----------------------------

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')

        if User.query.filter_by(username=username).first():
            flash('Username already exists')
            return redirect(url_for('signup'))

        if User.query.filter_by(email=email).first():
            flash('Email already registered')
            return redirect(url_for('signup'))

        user = User(
            username=username,
            email=email,
            password_hash=generate_password_hash(password)
        )
        db.session.add(user)
        db.session.commit()
        flash('Registration successful! Please login.')
        return redirect(url_for('login'))

    return render_template('signup.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()

        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            return redirect(url_for('predict'))
        else:
            flash('Invalid username or password')

    return render_template('login.html')

@app.route('/logout')
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/upload_resume', methods=['GET', 'POST'])
@login_required
def upload_resume():
    if request.method == 'POST':
        # Get the file from request
        file = request.files.get('resume')
        education = request.form.get('education')
        stream = request.form.get('stream')

        # Debug: Print received form data
        print(f"[DEBUG] Received: file={file}, education={education}, stream={stream}")

        # Only allow resume upload if education is 'degree'
        if education != 'degree':
            flash('Resume upload and prediction is only available for students who have completed/pursuing a degree.', 'danger')
            return redirect(request.url)

        if not stream or stream.strip() == '':
            flash('Please select your degree stream.', 'danger')
            return redirect(request.url)

        if not file:
            flash('No file uploaded. Please select a resume file to upload.', 'danger')
            return redirect(request.url)
        if not allowed_file(file.filename):
            flash('Invalid file type. Please upload a PDF or DOC/DOCX file.', 'danger')
            return redirect(request.url)
        
        try:
            # Save file to a temporary location
            filename = secure_filename(file.filename)
            with tempfile.NamedTemporaryFile(delete=False, dir=app.config['UPLOAD_FOLDER']) as temp_file:
                file.save(temp_file.name)
                temp_file_path = temp_file.name

            # Extract text
            if filename.lower().endswith('.pdf'):
                text = extract_text_from_pdf(temp_file_path)
            elif filename.lower().endswith('.docx'):
                text = extract_text_from_docx(temp_file_path)
            else:
                flash('Unsupported file format.', 'danger')
                os.unlink(temp_file_path)
                return redirect(request.url)

            # Detect actual degree/stream from resume text
            degree_keywords = ["B.Sc", "B.Com", "B.A", "BBA", "BCA", "B.Tech", "B.E", "B.Pharm", "Others"]
            detected_stream = None
            for keyword in degree_keywords:
                if keyword.lower() in text.lower():
                    detected_stream = keyword
                    break
            if detected_stream and detected_stream != stream:
                flash(f"The selected stream ('{stream}') does not match the graduation found in your resume ('{detected_stream}'). Please check your selection or upload the correct resume.", 'danger')
                os.unlink(temp_file_path)
                return redirect(request.url)

            # Analyze resume
            skills, certifications, experience, recommended_paths, recommended_courses = analyze_resume(text, education, stream)

            # Clean up the temporary file
            os.unlink(temp_file_path)
            
            return render_template('resume_analysis.html',
                                 skills=skills,
                                 certifications=certifications,
                                 experience=experience,
                                 education=education,
                                 stream=stream,
                                 recommended_paths=recommended_paths,
                                 recommended_courses=recommended_courses)
        
        except Exception as e:
            print(f"[ERROR] Exception during resume upload: {e}")
            flash(f'Error processing file: {str(e)}', 'danger')
            return redirect(request.url)
    
    return render_template('upload_resume.html')

@app.route('/predict', methods=['GET', 'POST'])
@login_required
def predict():
    if request.method == 'POST':
        path_type = request.form.get('path_type')
        career_prediction = request.form.get('career_prediction')
        if path_type and career_prediction:
            career_path = career_to_path.get(career_prediction, {})
            filtered_path = {}
            # Always build a full dictionary for the template
            full_career_path = {
                'after_10th': career_path.get('after_10th', []),
                'after_12th': career_path.get('after_12th', []),
                'recommended_courses': career_path.get('recommended_courses', []),
                'stream': career_path.get('stream', None),
                'jobs': career_path.get('jobs', []),
                'immediate_jobs_10th': [],
                'immediate_jobs_12th': [],
                'immediate_jobs_degree': [],
                'message': None
            }
            print(f'DEBUG full_career_path: {full_career_path}')
            # Optionally, add logic to populate immediate_jobs_* if you want
            if path_type == 'education':
                if not (full_career_path['after_10th'] or full_career_path['after_12th'] or full_career_path['recommended_courses']):
                    full_career_path['message'] = "No specific educational path data available for this career."
            else:
                if not (full_career_path['jobs']):
                    full_career_path['message'] = "No specific job path data available for this career."
            return render_template('predict.html', prediction=career_prediction, show_path_choice=True, career_path=full_career_path, path_type=path_type)

        try:
            # Get form data
            gender = request.form.get('gender')
            part_time_job = request.form.get('part_time_job')
            absence_days = float(request.form.get('absence_days', 0))
            extracurricular_activities = request.form.get('extracurricular_activities')
            weekly_self_study_hours = float(request.form.get('weekly_self_study_hours', 0))
            
            # Get scores
            math_score = float(request.form.get('math_score', 0))
            history_score = float(request.form.get('history_score', 0))
            physics_score = float(request.form.get('physics_score', 0))
            chemistry_score = float(request.form.get('chemistry_score', 0))
            biology_score = float(request.form.get('biology_score', 0))
            english_score = float(request.form.get('english_score', 0))
            geography_score = float(request.form.get('geography_score', 0))
            
            # Calculate total and average scores
            scores = [math_score, history_score, physics_score, chemistry_score,
                     biology_score, english_score, geography_score]
            total_score = sum(scores)
            avg_score = total_score / len(scores)
            
            # Prepare input data
            input_data = np.array([
                [1 if gender == 'male' else 0,
                 1 if part_time_job == 'yes' else 0,
                 absence_days,
                 1 if extracurricular_activities == 'yes' else 0,
                 weekly_self_study_hours,
                 math_score,
                 history_score,
                 physics_score,
                 chemistry_score,
                 biology_score,
                 english_score,
                 geography_score,
                 total_score,
                 avg_score]
            ], dtype=np.float32)
            
            if scaler:
                input_data = scaler.transform(input_data)
            else:
                flash("Scaler not loaded. Prediction may be affected.")
            
            input_data = input_data.reshape(1, 14, 1)
            
            if cnn_model:
                prediction = cnn_model.predict(input_data)
                predicted_class = np.argmax(prediction, axis=1)[0]
                career_prediction = career_map.get(predicted_class, "Unknown")
                
                if career_prediction == "Unknown":
                    flash("Result is inconclusive. Explore various career paths.")
                
                return render_template('predict.html',
                                     prediction=career_prediction,
                                     show_path_choice=True,
                                     career_path=None)
            else:
                flash("Model not loaded. Try again later.")
                return render_template('predict.html', prediction=None, career_path=None, show_path_choice=False)
        
        except Exception as e:
            print("❌ Error during prediction:")
            traceback.print_exc()
            flash('Error in prediction. Please check your inputs.')
            return render_template('predict.html', prediction=None, career_path=None, show_path_choice=False)
    
    return render_template('predict.html', prediction=None, career_path=None, show_path_choice=False)

@app.route('/explore_paths', methods=['GET', 'POST'])
@login_required
def explore_paths():
    try:
        if request.method == 'POST':
            current_education = request.form.get('education_level')
            path_type = request.form.get('path_type')
            field = request.form.get('field')
            stream = request.form.get('stream')

            # If only education_level is provided, show path type selection for 10th, else stream dropdown for 12th/degree
            if current_education == '10th' and not path_type and not stream and not field:
                return render_template('explore_paths.html',
                    current_education=current_education,
                    path_type=None,
                    field=None,
                    stream=None,
                    paths=None)
            if current_education in ['12th', 'degree'] and not path_type and not stream and not field:
                return render_template('explore_paths.html',
                    current_education=current_education,
                    path_type=None,
                    field=None,
                    stream=None,
                    paths=None)

            # Show jobs after 10th/job selection
            if current_education == '10th' and path_type == 'job' and request.form.get('job_type'):
                job_type = request.form.get('job_type')
                job_map = {
                    'government': "Government Sector Jobs",
                    'private': "Private Sector Jobs",
                    'other': "Other / Freelance / Self-Employment"
                }
                job_type_display = job_map.get(job_type, '')
                job_list = []
                jobs_dict = career_paths["After 10th (S.S.C)"]["Jobs in Today's Market"]
                if job_type_display:
                    job_list = jobs_dict.get(job_type_display, [])
                return render_template('explore_paths.html',
                    current_education=current_education,
                    path_type=path_type,
                    job_type=job_type,
                    job_type_display=job_type_display,
                    job_list=job_list)

            # Show jobs after 12th/job selection
            if current_education == '12th' and path_type == 'job' and request.form.get('job_type'):
                job_type = request.form.get('job_type')
                job_map = {
                    'government': "Government Sector Jobs",
                    'private': "Private Sector Jobs",
                    'other': "Other / Freelance / Self-Employment"
                }
                job_type_display = job_map.get(job_type, '')
                job_list = []
                jobs_dict = career_paths["After 12th (H.S.C)"]["Jobs in Today's Market"]
                if job_type_display:
                    job_list = jobs_dict.get(job_type_display, [])
                return render_template('explore_paths.html',
                    current_education=current_education,
                    path_type=path_type,
                    job_type=job_type,
                    job_type_display=job_type_display,
                    job_list=job_list)

            # Show jobs after degree/job selection
            if current_education == 'degree' and path_type == 'job' and request.form.get('job_type'):
                job_type = request.form.get('job_type')
                job_map = {
                    'government': "Government Sector Jobs",
                    'private': "Private Sector Jobs",
                    'other': "Other / Freelance / Startup / Self-Employment"
                }
                job_type_display = job_map.get(job_type, '')
                job_list = []
                try:
                    jobs_dict = career_paths["After Degree (Graduation)"]
                    print(f"[DEBUG] Degree job_type: {job_type}")
                    print(f"[DEBUG] Degree job_type_display: {job_type_display}")
                    print(f"[DEBUG] Degree jobs_dict keys: {list(jobs_dict.keys())}")
                    job_list = []
                    if job_type_display:
                        job_list = jobs_dict.get(job_type_display, [])
                        print(f"[DEBUG] Degree job_list: {job_list}")
                        if not job_list:
                            flash(f"No jobs found for {job_type_display}. Keys available: {list(jobs_dict.keys())}", 'error')
                    # Always return the template, even if job_list is empty
                    return render_template('explore_paths.html',
                        current_education=current_education,
                        path_type=path_type,
                        job_type=job_type,
                        job_type_display=job_type_display,
                        job_list=job_list)
                except Exception as e:
                    print(f"[ERROR] Degree job selection error: {str(e)}")
                    flash(f"Degree job selection error: {str(e)}", 'error')
                    return render_template('explore_paths.html',
                        current_education=current_education,
                        path_type=path_type,
                        job_type=job_type,
                        job_type_display=job_type_display,
                        job_list=[])
                    job_list = []
                return render_template('explore_paths.html',
                    current_education=current_education,
                    path_type=path_type,
                    job_type=job_type,
                    job_type_display=job_type_display,
                    job_list=job_list)

            # If education_level and path_type are provided, show stream dropdown for 10th/12th/degree
            if current_education in ['10th', '12th', 'degree'] and path_type and not stream and not field:
                return render_template('explore_paths.html',
                    current_education=current_education,
                    path_type=path_type,
                    field=None,
                    stream=None,
                    paths=None)

            # Display education tree for 10th, 12th and degree
            if path_type == 'education' and stream and current_education in ['10th', '12th', 'degree']:
                # Map dropdown stream value to dict key
                stream_map = {
                    '10th': {
                        'Intermediate': 'Intermediate',
                        'Polytechnic': 'Polytechnic',
                        'ITI': 'ITI (Industrial Training Institute)',
                        'ParaMedical': 'ParaMedical',
                        'Short Term Course': 'Short Term Course'
                    },
                    '12th': {
                        'MPC': 'MPC (Mathematics, Physics, Chemistry)',
                        'BiPC': 'BiPC (Biology, Physics, Chemistry)',
                        'MEC': 'MEC (Mathematics, Economics, Commerce)',
                        'CEC': 'CEC (Civics, Economics, Commerce)',
                        'HEC': 'HEC (History, Economics, Civics)'
                    },
                    'degree': {
                        'B.Sc': 'B.Sc',
                        'B.Com': 'B.Com',
                        'B.A': 'B.A',
                        'BBA': 'BBA',
                        'BCA': 'BCA',
                        'B.Tech': 'B.Tech / B.E',
                        'B.E': 'B.Tech / B.E',
                        'B.Pharm': 'B.Pharm',
                        'Others': 'Others (BJMC, BFA, BSW, etc.)'
                    }
                }
                key = stream_map.get(current_education, {}).get(stream)
                tree_dict = None
                if current_education == '10th':
                    tree_dict = career_paths.get('After 10th (S.S.C)', {}).get('Education Tree', {})
                elif current_education == '12th':
                    tree_dict = career_paths.get('After 12th (H.S.C)', {}).get('Education Tree', {})
                elif current_education == 'degree':
                    tree_dict = career_paths.get('After Degree (Graduation)', {}).get('Education Tree', {})
                education_tree = tree_dict.get(key) if tree_dict and key else None
                if not education_tree:
                    flash('No educational paths found for {}. Please try another field.'.format(stream), 'error')
                    return render_template('explore_paths.html',
                        current_education=current_education,
                        path_type=path_type,
                        stream=stream,
                        paths=None)
                return render_template('explore_paths.html',
                    current_education=current_education,
                    path_type=path_type,
                    stream=stream,
                    education_tree=education_tree)

            paths = {}
            try:
                if current_education == '10th':
                    # If stream is '10th Standard', show all classic post-10th options
                    if request.form.get('stream') == '10th Standard':
                        fields = [
                            'Engineering Diploma',
                            'Government Jobs',
                            'Medical Field',
                            'Animal Husbandry',
                            'Various Diploma Courses'
                        ]
                        paths = {
                            'title': 'Options after 10th Standard',
                            'fields': fields
                        }
                        return render_template('explore_paths.html',
                            current_education=current_education,
                            stream='10th Standard',
                            paths=paths)

                    # 10th Standard: educational vs job path
                    if path_type == 'education':
                        # Get the field data from career_paths
                        field_data = career_paths['After 10th (S.S.C)'].get(field, {})
                        if field_data:
                            paths = {
                                'title': field_data.get('title', field),
                                'options': field_data.get('options', []),
                                'courses': field_data.get('courses', []),
                                'benefit': field_data.get('benefit', ''),
                                'common_diplomas': field_data.get('common_diplomas', [])
                            }
                        else:
                            flash(f'No educational paths found for {field}. Please try another field.', 'warning')
                            return redirect(url_for('explore_paths'))
                    elif path_type == 'job':
                        # For jobs, we need to check all sections
                        job_list = []
                        for section in career_paths['After 10th (S.S.C)'].values():
                            if 'options' in section:
                                job_list.extend(section['options'])
                            if 'jobs' in section:
                                job_list.extend(section['jobs'])
                        if job_list:
                            paths = {
                                'title': field,
                                'options': list(set(job_list)),
                                'benefit': 'Explore various job opportunities after 10th standard'
                            }
                        else:
                            flash(f'No job paths found for {field}. Please try another field.', 'warning')
                            return redirect(url_for('explore_paths'))
                    else:
                        flash('Please select both path type and field.', 'warning')
                        return redirect(url_for('explore_paths'))
                elif current_education == '12th':
                    # 12th Standard: educational vs job path
                    if path_type == 'education' and field and stream:
                        # Handle different fields and streams
                        field_data = career_paths['After 12th (H.S.C)'].get('fields', {}).get(field, {})
                        if field == 'Science':
                            if stream == 'PCM':
                                paths = field_data.get('With PCM', {})
                            elif stream == 'PCB':
                                paths = field_data.get('With PCB', {})
                            elif stream == 'PCMB':
                                paths = field_data.get('With PCMB', {})
                        else:
                            paths = field_data
                    elif path_type == 'job' and field and stream:
                        field_data = career_paths['After 12th (H.S.C)'].get('fields', {}).get(field, {})
                        if field == 'Science':
                            if stream == 'PCM':
                                paths = {'title': 'PCM Jobs', 'options': field_data.get('Jobs', {}).get('PCM Jobs', [])}
                            elif stream == 'PCB':
                                paths = {'title': 'PCB Jobs', 'options': field_data.get('Jobs', {}).get('PCB Jobs', [])}
                        else:
                            paths = {'title': field, 'options': field_data.get('jobs', [])}
                    else:
                        paths = {}
                
                if not paths and current_education != '10th':
                    flash('Please select valid options', 'warning')
                    return redirect(url_for('explore_paths'))
                
                # Remove duplicates from job lists if any
                if 'jobs' in paths:
                    paths['jobs'] = list(dict.fromkeys(paths['jobs']))
                if 'immediate_jobs' in paths:
                    paths['immediate_jobs'] = list(dict.fromkeys(paths['immediate_jobs']))
                
                return render_template('explore_paths.html',
                                     current_education=current_education,
                                     path_type=path_type,
                                     field=field,
                                     stream=stream,
                                     paths=paths)
            
            except Exception as e:
                print(f"❌ Error in explore_paths: {str(e)}")
                traceback.print_exc()
                flash('An error occurred while processing your request.', 'error')
                return redirect(url_for('explore_paths'))
        
        # GET request - load interactive explorer wizard
        return render_template(
            'explore_paths.html',
            current_education=None,
            path_type=None,
            field=None,
            stream=None,
            fields=list(career_paths['After 10th (S.S.C)'].keys())
        )
    
    except Exception as e:
        print(f"❌ Unexpected error in explore_paths: {str(e)}")
        traceback.print_exc()
        flash('An unexpected error occurred. Please try again.', 'error')
        return redirect(url_for('home'))

# ----------------------------
# App Runner
# ----------------------------
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
