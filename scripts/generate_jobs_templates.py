"""
Stage 3 — Template-based synthetic job posting generation.

No API calls required. Uses structured templates with randomized
components to create realistic Jordanian job postings.

Generates postings for all gaps not already filled by LLM-generated files.
"""

import json
import random
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE_DIR = Path(__file__).resolve().parent.parent
GAP_SPEC = BASE_DIR / "data" / "processed" / "synthetic_gap_spec.json"
OUTPUT_DIR = BASE_DIR / "data" / "raw" / "synthetic"

CAREER_LEVEL_STRINGS = {"entry": "Entry Level", "junior": "Junior", "mid": "Mid Career"}

YEARS_EXP = {
    "entry": ["0-1", "0-2", "Fresh graduate", "No experience required"],
    "junior": ["1-3", "2-3", "1-2", "2+"],
    "mid": ["3-6", "4-7", "5+", "3-5", "4-6"],
}

LOCATIONS = ["Amman, Jordan"] * 7 + ["Irbid, Jordan", "Zarqa, Jordan", "Aqaba, Jordan"]

UNIVERSITIES = [
    "University of Jordan (الجامعة الأردنية)",
    "Hashemite University (الجامعة الهاشمية)",
    "Jordan University of Science and Technology (JUST)",
    "Yarmouk University (جامعة اليرموك)",
    "German Jordanian University (GJU)",
    "Al-Balqa Applied University",
    "Princess Sumaya University for Technology (PSUT)",
]

# ====================================================================
# Company pools
# ====================================================================
COMPANIES = {
    "tech": [
        {"name": "Aramex", "ar": "أرامكس", "ind": "Logistics / Information Technology", "desc": "a global logistics and transportation solutions company headquartered in Amman"},
        {"name": "Orange Jordan", "ar": "أورانج الأردن", "ind": "Telecommunications / IT", "desc": "Jordan's leading telecommunications provider and digital transformation partner"},
        {"name": "Zain Jordan", "ar": "زين الأردن", "ind": "Telecommunications / IT", "desc": "a major mobile telecommunications operator providing 4G/5G services across Jordan"},
        {"name": "Estarta Solutions", "ar": "إستارتا سولوشنز", "ind": "Information Technology / Outsourcing", "desc": "a leading Jordanian IT outsourcing and managed services provider"},
        {"name": "Mawdoo3", "ar": "موضوع", "ind": "Information Technology / AI", "desc": "Jordan's pioneering AI and Arabic content technology company"},
        {"name": "Optimiza", "ar": "اوبتيمايزا", "ind": "Information Technology", "desc": "a regional IT solutions and services company based in Amman"},
        {"name": "ESKADENIA Software", "ar": "اسكدينيا سوفتوير", "ind": "Software Development", "desc": "a Jordanian software company specializing in insurance, telecom, and financial solutions"},
        {"name": "Progressoft", "ar": "بروجرسوفت", "ind": "Information Technology / FinTech", "desc": "a leading provider of real-time payment solutions for central banks and financial institutions"},
        {"name": "Umniah", "ar": "أمنية", "ind": "Telecommunications", "desc": "one of Jordan's fastest-growing mobile operators and digital services providers"},
        {"name": "Tamatem Games", "ar": "تماتم", "ind": "Information Technology / Gaming", "desc": "the leading mobile games publisher in the Arabic-speaking market, headquartered in Amman"},
        {"name": "Capital Bank", "ar": "بنك المال", "ind": "Banking / Digital Technology", "desc": "a Jordanian commercial bank investing heavily in digital banking and technology innovation"},
        {"name": "Arab Bank", "ar": "البنك العربي", "ind": "Banking / Information Technology", "desc": "one of the largest financial institutions in the Middle East, with global digital operations centered in Amman"},
        {"name": "Jordan Kuwait Bank", "ar": "البنك الأردني الكويتي", "ind": "Banking / Technology", "desc": "a leading Jordanian bank with a strong focus on technology-driven financial services"},
    ],
    "business_finance": [
        {"name": "Hikma Pharmaceuticals", "ar": "حكمة للأدوية", "ind": "Pharmaceutical / Corporate", "desc": "a multinational pharmaceutical company founded in Amman, listed on the London Stock Exchange"},
        {"name": "Bank al Etihad", "ar": "بنك الاتحاد", "ind": "Banking and Financial Services", "desc": "one of the largest commercial banks in Jordan providing comprehensive financial services"},
        {"name": "Royal Jordanian", "ar": "الملكية الأردنية", "ind": "Aviation / Corporate", "desc": "Jordan's flag carrier airline and a member of the oneworld alliance"},
        {"name": "GIZ Jordan", "ar": "الوكالة الألمانية للتعاون الدولي", "ind": "International Development", "desc": "the German development agency supporting sustainable development programs across Jordan"},
        {"name": "Norwegian Refugee Council", "ar": "المجلس النرويجي للاجئين", "ind": "Humanitarian / NGO", "desc": "an international humanitarian organization providing assistance to refugees and displaced populations in Jordan"},
        {"name": "Housing Bank", "ar": "بنك الإسكان", "ind": "Banking and Financial Services", "desc": "one of the largest banks in Jordan, providing retail and corporate banking services across the Kingdom"},
        {"name": "Cairo Amman Bank", "ar": "بنك القاهرة عمان", "ind": "Banking and Financial Services", "desc": "a prominent Jordanian commercial bank with a wide network of branches serving communities nationwide"},
        {"name": "PwC Jordan", "ar": "برايس ووترهاوس كوبرز", "ind": "Accounting / Consulting", "desc": "the Jordanian office of a global professional services network providing audit, tax, and consulting services"},
        {"name": "Deloitte Jordan", "ar": "ديلويت الأردن", "ind": "Accounting / Consulting", "desc": "a leading professional services firm offering audit, consulting, financial advisory, and tax services in Jordan"},
        {"name": "Safeway Jordan", "ar": "سيفوي الأردن", "ind": "Retail / FMCG", "desc": "a leading supermarket chain in Jordan with a strong focus on operational excellence and customer service"},
        {"name": "Aramex", "ar": "أرامكس", "ind": "Logistics and Supply Chain", "desc": "a global logistics and transportation company headquartered in Amman"},
        {"name": "Jordan Commercial Bank", "ar": "البنك التجاري الأردني", "ind": "Banking and Financial Services", "desc": "a Jordanian commercial bank committed to providing innovative financial solutions"},
        {"name": "Bank of Jordan", "ar": "بنك الأردن", "ind": "Banking and Financial Services", "desc": "one of the oldest and most established commercial banks in the Hashemite Kingdom of Jordan"},
    ],
}

# ====================================================================
# Role definitions with templates
# ====================================================================
ROLES = {
    "tech": {
        "entry": [
            {"title": "Junior Software Developer", "degree": "Bachelor's in Computer Science, Software Engineering, or related field",
             "skills": ["Java", "Python", "C#", "Git", "SQL", "REST APIs", "Agile/Scrum", "OOP principles"],
             "tools": ["Visual Studio Code", "IntelliJ IDEA", "GitHub", "Jira", "Postman"],
             "resp_core": ["Write clean, maintainable code following team coding standards", "Participate in code reviews and learn from senior developers", "Debug and fix software defects reported by QA or end-users", "Develop unit tests to ensure code quality and reliability", "Collaborate with cross-functional teams to understand requirements", "Support deployment of new releases to staging and production", "Document code, APIs, and technical decisions"],
             "resp_extra": ["Integrate frontend interfaces with backend APIs", "Assist in database schema design and query optimization", "Attend daily stand-ups and sprint planning sessions", "Contribute to technical documentation and knowledge base", "Research new libraries, tools, and frameworks for potential adoption", "Monitor application logs and help investigate production issues"]},
            {"title": "QA Tester", "degree": "Bachelor's in Computer Science, IT, or related field",
             "skills": ["Manual testing", "Test case design", "Bug tracking", "Selenium basics", "SQL", "API testing", "SDLC knowledge", "Regression testing"],
             "tools": ["Jira", "TestRail", "Postman", "Selenium WebDriver", "Chrome DevTools"],
             "resp_core": ["Execute test cases and document results for web and mobile applications", "Report bugs with clear reproduction steps and severity classification", "Verify bug fixes and perform regression testing", "Collaborate with developers to understand feature requirements", "Participate in sprint planning and provide testing time estimates", "Maintain test documentation and test case repositories"],
             "resp_extra": ["Assist in developing automated test scripts under guidance", "Test REST APIs using Postman and verify response data", "Perform compatibility testing across browsers and devices", "Review requirements and user stories for testability", "Participate in daily QA standups and status reporting"]},
            {"title": "IT Support Specialist", "degree": "Bachelor's in Information Technology, Computer Science, or related field",
             "skills": ["Windows/Linux administration", "Networking basics (TCP/IP, DNS, DHCP)", "Active Directory", "Helpdesk ticketing", "Hardware troubleshooting", "Office 365"],
             "tools": ["ServiceNow", "Microsoft 365 Admin Center", "Remote Desktop", "Wireshark"],
             "resp_core": ["Provide first-line technical support to employees via phone, email, and in-person", "Troubleshoot hardware, software, and network issues", "Set up and configure workstations, laptops, and peripherals for new employees", "Manage user accounts in Active Directory and Office 365", "Document support tickets and maintain knowledge base articles", "Escalate complex issues to senior IT staff"],
             "resp_extra": ["Assist with network infrastructure maintenance and monitoring", "Support conference room AV equipment and video conferencing systems", "Help maintain inventory of IT assets and equipment", "Participate in IT security awareness training delivery"]},
            {"title": "Junior Data Analyst", "degree": "Bachelor's in Computer Science, Statistics, Business Analytics, or related field",
             "skills": ["SQL", "Excel (advanced)", "Python or R basics", "Data visualization", "Statistics fundamentals", "Critical thinking"],
             "tools": ["Power BI", "Tableau", "Excel", "Google Analytics", "Jupyter Notebooks"],
             "resp_core": ["Collect, clean, and organize data from various internal and external sources", "Create dashboards and visualizations to support business decision-making", "Write SQL queries to extract and analyze data from relational databases", "Prepare weekly and monthly reports for management and stakeholders", "Identify data quality issues and suggest improvements", "Support senior analysts with ad-hoc data requests"],
             "resp_extra": ["Automate routine reporting tasks using Python or Excel macros", "Conduct basic statistical analysis on business metrics", "Present data findings to non-technical stakeholders in clear, actionable terms", "Document data sources, definitions, and transformation logic"]},
            {"title": "Junior Web Developer", "degree": "Bachelor's in Computer Science, Web Development, or related field",
             "skills": ["HTML5", "CSS3", "JavaScript", "React or Angular basics", "Responsive design", "Git", "REST APIs"],
             "tools": ["VS Code", "Chrome DevTools", "Figma", "GitHub", "npm"],
             "resp_core": ["Develop and maintain responsive web pages and user interfaces", "Implement designs from UI/UX team using HTML, CSS, and JavaScript", "Integrate frontend components with backend APIs", "Ensure cross-browser compatibility and mobile responsiveness", "Write clean, well-documented code following team standards", "Participate in code reviews and incorporate feedback"],
             "resp_extra": ["Optimize website performance and loading speed", "Assist with SEO best practices and web accessibility standards", "Test and debug frontend issues across devices and browsers", "Contribute to component library and design system"]},
            {"title": "Junior Mobile Developer", "degree": "Bachelor's in Computer Science, Software Engineering, or related field",
             "skills": ["Flutter or React Native", "Dart or JavaScript", "Mobile UI design", "REST API integration", "Git", "Firebase basics"],
             "tools": ["Android Studio", "Xcode", "VS Code", "Firebase Console", "Postman"],
             "resp_core": ["Develop and maintain mobile applications for Android and iOS platforms", "Implement UI designs following platform-specific guidelines", "Integrate mobile apps with backend services via REST APIs", "Write unit tests and perform debugging on mobile devices", "Publish app updates to Google Play Store and Apple App Store", "Collaborate with UI/UX designers to deliver intuitive interfaces"],
             "resp_extra": ["Implement push notifications and in-app messaging", "Optimize app performance and reduce battery consumption", "Assist with app store optimization (ASO) and release management", "Research new mobile development frameworks and tools"]},
            {"title": "Help Desk Technician", "degree": "Diploma or Bachelor's in IT, Computer Science, or related field",
             "skills": ["Customer service", "Windows troubleshooting", "Office 365", "Networking basics", "Ticketing systems", "Patience and communication"],
             "tools": ["Zendesk", "TeamViewer", "Microsoft Teams", "Active Directory"],
             "resp_core": ["Respond to and resolve technical support tickets within SLA timelines", "Guide users through basic troubleshooting steps via phone and remote access", "Install, configure, and update software applications on user workstations", "Reset passwords, manage user permissions, and maintain account security", "Create and maintain technical support documentation", "Track and report recurring technical issues to IT management"],
             "resp_extra": ["Assist with onboarding new employees — set up laptops, email, and system access", "Support VPN setup and remote working configurations", "Coordinate with vendors for hardware warranty and repairs"]},
            {"title": "Junior DevOps Engineer", "degree": "Bachelor's in Computer Science, IT, or related field",
             "skills": ["Linux administration", "Docker basics", "CI/CD concepts", "Git", "Bash scripting", "Cloud basics (AWS or Azure)", "Networking"],
             "tools": ["Jenkins", "Docker", "GitHub Actions", "AWS Console", "Terraform basics"],
             "resp_core": ["Assist in managing CI/CD pipelines for development teams", "Monitor server health, application logs, and alert systems", "Support containerization of applications using Docker", "Help maintain cloud infrastructure on AWS or Azure", "Write automation scripts for routine operational tasks", "Collaborate with development teams on deployment processes"],
             "resp_extra": ["Assist with infrastructure-as-code practices using Terraform", "Help maintain staging and production environments", "Document deployment procedures and runbooks", "Participate in on-call rotation for production support"]},
            {"title": "Junior UI/UX Designer", "degree": "Bachelor's in Graphic Design, HCI, or related field",
             "skills": ["Figma", "Adobe XD", "User research basics", "Wireframing", "Prototyping", "Design thinking", "Typography and color theory"],
             "tools": ["Figma", "Adobe Creative Suite", "Miro", "InVision", "Zeplin"],
             "resp_core": ["Create wireframes, mockups, and interactive prototypes for web and mobile apps", "Conduct basic user research including surveys and usability tests", "Design user interfaces that are intuitive, accessible, and visually appealing", "Collaborate with developers to ensure accurate implementation of designs", "Maintain and contribute to the company's design system and component library", "Present design concepts to stakeholders and incorporate feedback"],
             "resp_extra": ["Create visual assets — icons, illustrations, and marketing materials", "Analyze competitor products and identify UX improvement opportunities", "Document design specifications and handoff materials for developers"]},
            {"title": "Fresh Graduate Software Engineer", "degree": "Bachelor's in Computer Science, Software Engineering, or related field",
             "skills": ["Python", "Java or C++", "Data structures and algorithms", "OOP", "SQL", "Git", "Problem-solving"],
             "tools": ["Visual Studio Code", "GitHub", "Eclipse or IntelliJ", "MySQL Workbench"],
             "resp_core": ["Participate in the full software development lifecycle under senior mentorship", "Write well-structured code in Python, Java, or C# for internal applications", "Debug and resolve software issues with guidance from the team lead", "Contribute to code reviews and learn engineering best practices", "Develop unit tests and participate in integration testing", "Document technical specifications and design decisions"],
             "resp_extra": ["Attend engineering knowledge-sharing sessions and tech talks", "Research and evaluate new technologies relevant to ongoing projects", "Assist in requirements gathering meetings with business analysts", "Contribute to sprint retrospectives and process improvement discussions"]},
            {"title": "Network Support Technician", "degree": "Bachelor's or Diploma in Network Engineering, IT, or related field",
             "skills": ["TCP/IP", "DNS/DHCP", "LAN/WAN", "Router/switch configuration", "Network monitoring", "VPN", "Firewall basics"],
             "tools": ["Wireshark", "SolarWinds", "Cisco CLI", "PuTTY", "Nagios"],
             "resp_core": ["Monitor network performance and respond to alerts and outages", "Configure and maintain routers, switches, and access points", "Troubleshoot network connectivity issues for end-users and servers", "Assist with VPN setup and remote access configurations", "Document network topology, configurations, and troubleshooting procedures", "Support network security measures including firewall rule management"],
             "resp_extra": ["Help plan and execute network infrastructure upgrades", "Assist with cable management and physical network installations", "Coordinate with ISPs and telecom providers for WAN services"]},
            {"title": "Junior Database Administrator", "degree": "Bachelor's in Computer Science, Information Systems, or related field",
             "skills": ["SQL Server or Oracle or PostgreSQL", "SQL querying", "Backup/restore procedures", "Database monitoring", "Performance basics", "Data integrity"],
             "tools": ["SQL Server Management Studio", "Oracle SQL Developer", "pgAdmin", "Azure Data Studio"],
             "resp_core": ["Monitor database performance and respond to alerts", "Execute routine backup and restore procedures", "Write and optimize SQL queries for reporting and data extraction", "Manage database user accounts and permissions", "Assist with database migrations and upgrades", "Document database schemas, procedures, and operational runbooks"],
             "resp_extra": ["Help implement data retention and archival policies", "Assist senior DBAs with performance tuning and index optimization", "Support developers with database design reviews"]},
            {"title": "Junior Cloud Engineer", "degree": "Bachelor's in Computer Science, IT, or related field",
             "skills": ["AWS or Azure fundamentals", "Linux", "Networking", "Docker", "IAM", "Cloud security basics", "Scripting (Bash/Python)"],
             "tools": ["AWS Console", "Azure Portal", "Terraform", "CloudWatch", "S3"],
             "resp_core": ["Assist in provisioning and managing cloud resources on AWS or Azure", "Monitor cloud infrastructure costs and suggest optimization opportunities", "Support application deployment to cloud environments", "Help implement security best practices including IAM policies and encryption", "Maintain documentation for cloud architecture and procedures", "Troubleshoot cloud-related issues escalated from development teams"],
             "resp_extra": ["Assist with disaster recovery planning and testing", "Help automate infrastructure provisioning using Terraform or CloudFormation", "Research new cloud services and evaluate their potential for the organization"]},
            {"title": "Junior Cybersecurity Analyst", "degree": "Bachelor's in Cybersecurity, Computer Science, or related field",
             "skills": ["Security monitoring", "SIEM tools", "Incident response basics", "Vulnerability scanning", "Network security", "Security frameworks (ISO 27001, NIST)"],
             "tools": ["Splunk or QRadar", "Nessus", "Wireshark", "CrowdStrike", "Burp Suite"],
             "resp_core": ["Monitor security alerts from SIEM and endpoint detection systems", "Investigate potential security incidents and escalate as appropriate", "Conduct vulnerability scans and assist with remediation tracking", "Help maintain security documentation and incident response playbooks", "Support security awareness training programs for employees", "Assist in compliance audits and security assessments"],
             "resp_extra": ["Research emerging cyber threats and update the team on relevant advisories", "Help manage firewall rules and access control lists", "Support DLP (Data Loss Prevention) monitoring and investigation"]},
            {"title": "Junior Python Developer", "degree": "Bachelor's in Computer Science, Software Engineering, or related field",
             "skills": ["Python", "Django or Flask", "SQL", "REST APIs", "Git", "Linux basics", "Testing (pytest)"],
             "tools": ["PyCharm", "VS Code", "Docker", "PostgreSQL", "Postman"],
             "resp_core": ["Develop backend services and APIs using Python (Django/Flask)", "Write clean, testable code with proper error handling", "Design and interact with relational databases using SQLAlchemy or Django ORM", "Build and consume RESTful APIs for internal and external integrations", "Write unit and integration tests using pytest", "Participate in code reviews and pair programming sessions"],
             "resp_extra": ["Assist with data processing scripts and automation tasks", "Help containerize applications using Docker", "Contribute to API documentation using Swagger or similar tools"]},
            {"title": "Junior React Developer", "degree": "Bachelor's in Computer Science, Software Engineering, or related field",
             "skills": ["React.js", "JavaScript/TypeScript", "HTML/CSS", "State management (Redux)", "REST APIs", "Git", "Responsive design"],
             "tools": ["VS Code", "Chrome DevTools", "npm/yarn", "Storybook", "Figma"],
             "resp_core": ["Build reusable UI components using React.js and TypeScript", "Implement responsive designs based on Figma mockups", "Integrate frontend with backend REST APIs and handle state management", "Write unit tests using Jest and React Testing Library", "Optimize component rendering and application performance", "Participate in agile development cycles and daily standups"],
             "resp_extra": ["Contribute to the shared component library and design system", "Assist in accessibility (a11y) audits and improvements", "Research and evaluate new frontend libraries and tools"]},
            {"title": "Software Engineering Trainee", "degree": "Bachelor's in Computer Science, Software Engineering, or related field",
             "skills": ["Any programming language", "Problem-solving", "OOP basics", "SQL basics", "Git basics", "Willingness to learn"],
             "tools": ["VS Code", "GitHub", "Slack", "Trello or Jira"],
             "resp_core": ["Complete a structured training program covering the company's technology stack", "Work on real projects under the guidance of assigned mentors", "Attend technical workshops, code reviews, and knowledge-sharing sessions", "Complete coding exercises and mini-projects to demonstrate progress", "Document learning outcomes and contribute to internal knowledge bases", "Shadow senior engineers during design reviews and architecture discussions"],
             "resp_extra": ["Rotate across 2-3 teams to gain broad exposure to different technologies", "Participate in hackathons and innovation challenges organized by the company", "Present a capstone project to the engineering leadership at the end of the program"]},
            {"title": "Junior Android Developer", "degree": "Bachelor's in Computer Science, Software Engineering, or related field",
             "skills": ["Kotlin or Java", "Android SDK", "MVVM architecture", "REST APIs", "Git", "Material Design", "Firebase"],
             "tools": ["Android Studio", "Firebase Console", "Postman", "Gradle"],
             "resp_core": ["Develop and maintain Android applications following Material Design guidelines", "Implement features based on product requirements and UI/UX specifications", "Integrate mobile apps with backend services using REST APIs and Retrofit", "Write unit tests and UI tests to ensure application quality", "Debug and resolve issues reported by QA and beta testers", "Publish app updates to Google Play Store"],
             "resp_extra": ["Implement analytics and crash reporting using Firebase", "Optimize app performance — startup time, memory usage, battery consumption", "Assist with CI/CD pipeline setup for Android builds"]},
            {"title": "Junior iOS Developer", "degree": "Bachelor's in Computer Science, Software Engineering, or related field",
             "skills": ["Swift", "UIKit or SwiftUI", "iOS SDK", "REST APIs", "Git", "Core Data", "MVC/MVVM patterns"],
             "tools": ["Xcode", "CocoaPods/SPM", "TestFlight", "Firebase", "Instruments"],
             "resp_core": ["Develop and maintain iOS applications using Swift and SwiftUI/UIKit", "Implement intuitive user interfaces following Apple's Human Interface Guidelines", "Integrate with backend services via REST APIs and handle data persistence", "Write unit tests and UI tests using XCTest framework", "Debug issues using Xcode Instruments and crash logs", "Manage TestFlight beta distributions and App Store submissions"],
             "resp_extra": ["Implement push notifications and deep linking", "Optimize app size and performance for various iPhone models", "Research and evaluate new iOS frameworks and best practices"]},
            {"title": "Graduate Data Engineer", "degree": "Bachelor's in Computer Science, Data Science, or related field",
             "skills": ["Python", "SQL", "ETL concepts", "Data warehousing basics", "Linux", "Cloud basics"],
             "tools": ["Apache Airflow", "PostgreSQL", "AWS S3", "Jupyter", "dbt"],
             "resp_core": ["Build and maintain ETL pipelines to ingest data from various sources", "Write SQL queries for data transformation and quality checks", "Help maintain data warehouse schemas and documentation", "Monitor pipeline execution and troubleshoot failures", "Collaborate with data analysts to understand data requirements", "Document data lineage, transformations, and business rules"],
             "resp_extra": ["Assist with data quality monitoring and alerting", "Help evaluate and implement new data tools and technologies", "Support data migration projects and schema evolution"]},
            {"title": "IT Operations Trainee", "degree": "Bachelor's or Diploma in IT, Computer Science, or related field",
             "skills": ["Windows/Linux basics", "Networking fundamentals", "Monitoring tools", "Scripting basics", "Documentation", "Customer service"],
             "tools": ["Nagios", "Grafana", "ServiceNow", "Remote Desktop", "PowerShell"],
             "resp_core": ["Monitor server and network infrastructure using monitoring dashboards", "Respond to system alerts and perform initial triage of incidents", "Assist with user account management and access provisioning", "Support backup operations and disaster recovery testing", "Maintain documentation for IT operations procedures", "Provide basic technical support during off-hours as part of rotation"],
             "resp_extra": ["Assist with server patching and maintenance windows", "Help maintain inventory of IT infrastructure assets", "Shadow senior engineers during incident response procedures"]},
        ],
        "junior": [
            {"title": "Software Developer", "degree": "Bachelor's in Computer Science or Software Engineering",
             "skills": ["Java or C# or Python", "Spring Boot or .NET or Django", "SQL", "REST APIs", "Git", "Docker", "Agile/Scrum", "Design patterns"],
             "tools": ["IntelliJ IDEA", "GitHub", "Docker", "Jenkins", "Jira", "Postman"],
             "resp_core": ["Design and implement backend services and APIs for business applications", "Write production-quality code with comprehensive unit and integration tests", "Participate actively in code reviews — both as reviewer and author", "Collaborate with product managers and UX designers to refine requirements", "Troubleshoot and resolve production issues within SLA", "Contribute to architecture decisions and technical design documents", "Mentor junior developers and interns on coding best practices"],
             "resp_extra": ["Optimize application performance through profiling and refactoring", "Support CI/CD pipeline maintenance and improvement", "Evaluate third-party libraries and tools for project adoption", "Contribute to engineering blog posts and internal tech talks"]},
            {"title": ".NET Developer", "degree": "Bachelor's in Computer Science, Software Engineering, or related field",
             "skills": ["C#", ".NET Core / .NET 6+", "ASP.NET Web API", "Entity Framework", "SQL Server", "Git", "Azure basics", "Design patterns"],
             "tools": ["Visual Studio", "Azure DevOps", "SQL Server Management Studio", "Swagger", "NuGet"],
             "resp_core": ["Develop and maintain web applications and APIs using ASP.NET Core", "Design and implement database schemas using Entity Framework and SQL Server", "Build RESTful services following clean architecture principles", "Write unit tests using xUnit/NUnit and maintain code coverage targets", "Participate in sprint planning, daily standups, and retrospectives", "Review pull requests and provide constructive technical feedback"],
             "resp_extra": ["Assist with deployment to Azure cloud services", "Implement caching strategies to improve application performance", "Integrate with third-party payment and notification services", "Support legacy application modernization initiatives"]},
            {"title": "Mobile App Developer", "degree": "Bachelor's in Computer Science, Software Engineering, or related field",
             "skills": ["Flutter/Dart or React Native", "State management", "REST API integration", "Firebase", "Git", "Mobile architecture patterns", "UI/UX sensibility"],
             "tools": ["Android Studio", "Xcode", "VS Code", "Firebase", "Postman", "Figma"],
             "resp_core": ["Develop cross-platform mobile applications using Flutter or React Native", "Implement complex UI components with smooth animations and transitions", "Integrate with backend services, payment gateways, and push notification systems", "Ensure app performance, security, and reliability across devices", "Write unit and widget tests to maintain code quality", "Collaborate with designers to translate mockups into pixel-perfect interfaces", "Manage app releases on Google Play Store and Apple App Store"],
             "resp_extra": ["Implement offline-first capabilities and local caching strategies", "Optimize app size and startup performance", "Research and evaluate new mobile development tools and practices"]},
            {"title": "Data Analyst", "degree": "Bachelor's in Statistics, Computer Science, Business Analytics, or related field",
             "skills": ["SQL (advanced)", "Python (pandas, numpy)", "Data visualization", "Statistical analysis", "Excel (expert)", "Business intelligence", "Communication"],
             "tools": ["Power BI", "Tableau", "Python/Jupyter", "SQL Server", "Google Analytics"],
             "resp_core": ["Design and maintain dashboards that track key business KPIs", "Perform deep-dive analysis on business data to identify trends and opportunities", "Write complex SQL queries to extract and transform data from multiple sources", "Present analytical findings to management with clear, actionable recommendations", "Develop automated reporting solutions to replace manual processes", "Collaborate with stakeholders across departments to understand data needs"],
             "resp_extra": ["Build predictive models for business forecasting", "Conduct A/B test analysis and provide statistical interpretation", "Maintain data documentation and metadata catalogs", "Support data governance initiatives and quality improvement"]},
            {"title": "QA Engineer", "degree": "Bachelor's in Computer Science, IT, or related field",
             "skills": ["Test automation (Selenium/Cypress)", "API testing", "Performance testing basics", "SQL", "Test planning", "CI/CD integration", "Bug tracking"],
             "tools": ["Selenium WebDriver", "Cypress", "Postman/Newman", "JMeter", "Jenkins", "Jira", "TestRail"],
             "resp_core": ["Design, develop, and maintain automated test suites for web and API testing", "Create comprehensive test plans and test strategies for new features", "Execute performance and load tests using JMeter or similar tools", "Integrate automated tests into CI/CD pipelines", "Analyze test results, identify patterns, and report quality metrics", "Collaborate with developers to establish testable requirements and acceptance criteria"],
             "resp_extra": ["Implement test data management strategies", "Coach junior QA testers on automation frameworks and best practices", "Evaluate new testing tools and make adoption recommendations"]},
            {"title": "Network Engineer", "degree": "Bachelor's in Network Engineering, Computer Science, or related field",
             "skills": ["Cisco routing/switching", "TCP/IP advanced", "Firewalls (FortiGate, Palo Alto)", "VPN technologies", "Network monitoring", "VLAN/WLAN", "Troubleshooting"],
             "tools": ["Cisco IOS", "FortiGate", "SolarWinds", "Wireshark", "PRTG"],
             "resp_core": ["Design, implement, and maintain LAN/WAN network infrastructure", "Configure and manage routers, switches, firewalls, and wireless controllers", "Monitor network performance and proactively resolve bottlenecks", "Implement and maintain VPN tunnels for remote and branch connectivity", "Plan and execute network upgrades with minimal downtime", "Maintain detailed network documentation including topology diagrams and IP schemas"],
             "resp_extra": ["Implement network segmentation and security policies", "Support disaster recovery and business continuity planning for network services", "Evaluate new networking technologies and present findings to IT leadership"]},
            {"title": "Frontend Developer", "degree": "Bachelor's in Computer Science, Software Engineering, or related field",
             "skills": ["React.js or Angular or Vue.js", "TypeScript", "HTML5/CSS3/SASS", "State management", "REST APIs", "Testing (Jest)", "Responsive/accessible design"],
             "tools": ["VS Code", "Webpack/Vite", "Storybook", "Chrome DevTools", "Figma", "npm/yarn"],
             "resp_core": ["Build and maintain responsive, accessible web applications using modern frameworks", "Implement complex UI features with smooth interactions and animations", "Optimize frontend performance — bundle size, rendering, lazy loading", "Write comprehensive unit and integration tests", "Collaborate closely with backend developers on API contracts", "Contribute to and maintain the shared component library and design system"],
             "resp_extra": ["Champion web accessibility (WCAG 2.1) across the product", "Implement internationalization (i18n) and RTL support for Arabic", "Mentor junior frontend developers and conduct training sessions"]},
            {"title": "Backend Developer", "degree": "Bachelor's in Computer Science, Software Engineering, or related field",
             "skills": ["Node.js or Java or Python", "REST API design", "SQL and NoSQL databases", "Docker", "Message queues", "Authentication (JWT, OAuth)", "Caching (Redis)"],
             "tools": ["VS Code or IntelliJ", "Docker", "PostgreSQL", "MongoDB", "Redis", "Postman"],
             "resp_core": ["Design and implement scalable backend services and RESTful APIs", "Model and manage relational and NoSQL databases for business applications", "Implement authentication, authorization, and data validation layers", "Write comprehensive tests and maintain high code coverage", "Optimize API performance through caching, pagination, and query optimization", "Participate in system design discussions and contribute to architecture decisions"],
             "resp_extra": ["Implement event-driven architectures using message queues (RabbitMQ, Kafka)", "Support containerized deployment using Docker and Kubernetes", "Build background job processing for scheduled and batch operations"]},
            {"title": "DevOps Engineer", "degree": "Bachelor's in Computer Science, IT, or related field",
             "skills": ["CI/CD (Jenkins, GitLab CI)", "Docker & Kubernetes", "AWS or Azure", "Terraform", "Linux administration", "Monitoring (Prometheus, Grafana)", "Scripting (Bash, Python)"],
             "tools": ["Jenkins", "Docker", "Kubernetes", "Terraform", "Ansible", "Prometheus", "Grafana"],
             "resp_core": ["Build and maintain CI/CD pipelines for multiple development teams", "Manage containerized applications using Docker and Kubernetes", "Provision and manage cloud infrastructure using Infrastructure as Code (Terraform)", "Implement comprehensive monitoring, alerting, and logging solutions", "Automate repetitive operational tasks through scripting", "Support production deployments and participate in on-call rotation"],
             "resp_extra": ["Implement security scanning in CI/CD pipelines (SAST, DAST)", "Optimize cloud costs through resource right-sizing and reserved instances", "Drive adoption of DevOps best practices across engineering teams"]},
            {"title": "UI/UX Designer", "degree": "Bachelor's in Graphic Design, HCI, Interactive Media, or related field",
             "skills": ["Figma (expert)", "User research", "Wireframing & prototyping", "Usability testing", "Design systems", "Accessibility", "Information architecture"],
             "tools": ["Figma", "Adobe Creative Suite", "Miro", "Maze", "Hotjar"],
             "resp_core": ["Lead the design process from research through delivery for product features", "Conduct user research — interviews, surveys, usability tests — and synthesize findings", "Create detailed wireframes, user flows, and interactive prototypes", "Maintain and evolve the product's design system and component library", "Collaborate with product managers to translate business requirements into user-centered designs", "Work closely with engineers to ensure faithful implementation of designs"],
             "resp_extra": ["Advocate for accessibility and inclusive design practices", "Analyze product analytics to inform design decisions", "Create motion design specifications for interactive elements"]},
            {"title": "System Administrator", "degree": "Bachelor's in IT, Computer Science, or related field",
             "skills": ["Windows Server", "Linux (RHEL/Ubuntu)", "Active Directory", "VMware/Hyper-V", "Backup solutions", "Patch management", "PowerShell/Bash"],
             "tools": ["VMware vSphere", "Veeam", "SCCM", "Nagios", "PowerShell"],
             "resp_core": ["Manage and maintain Windows and Linux server infrastructure", "Administer Active Directory, Group Policy, and DNS/DHCP services", "Manage virtualization platforms (VMware or Hyper-V)", "Implement and monitor backup and disaster recovery procedures", "Perform regular server patching and security updates", "Troubleshoot and resolve server-related incidents within SLA"],
             "resp_extra": ["Plan and execute server migrations and hardware refreshes", "Implement and manage storage solutions (SAN/NAS)", "Automate administrative tasks using PowerShell or Bash scripts"]},
            {"title": "Database Administrator", "degree": "Bachelor's in Computer Science, Information Systems, or related field",
             "skills": ["SQL Server or Oracle or PostgreSQL", "Performance tuning", "Backup & recovery", "High availability (AlwaysOn, RAC)", "Index optimization", "Database security"],
             "tools": ["SQL Server Management Studio", "Oracle Enterprise Manager", "pgAdmin", "SolarWinds DPA"],
             "resp_core": ["Administer and maintain production database systems ensuring high availability", "Monitor database performance and proactively tune queries and indexes", "Implement and test backup and disaster recovery procedures", "Manage database security — users, roles, permissions, encryption", "Plan and execute database migrations, upgrades, and patches", "Provide database support to application development teams"],
             "resp_extra": ["Design and implement database replication and high-availability solutions", "Evaluate and recommend database technologies for new projects", "Automate routine DBA tasks using stored procedures and scripts"]},
            {"title": "Cloud Engineer", "degree": "Bachelor's in Computer Science, IT, or related field",
             "skills": ["AWS or Azure (certified preferred)", "Terraform", "Docker & Kubernetes", "Networking (VPC, subnets)", "IAM & security", "Cost optimization", "Monitoring"],
             "tools": ["AWS Console/CLI", "Terraform", "CloudWatch", "Kubernetes", "Ansible"],
             "resp_core": ["Design and manage cloud infrastructure on AWS or Azure", "Implement Infrastructure as Code using Terraform or CloudFormation", "Manage Kubernetes clusters for containerized application deployment", "Implement security best practices — IAM, encryption, network policies", "Monitor cloud costs and implement optimization strategies", "Support migration of on-premises workloads to the cloud"],
             "resp_extra": ["Implement automated scaling policies for production workloads", "Design and maintain disaster recovery architectures", "Evaluate new cloud services and create proof-of-concept implementations"]},
            {"title": "Cybersecurity Analyst", "degree": "Bachelor's in Cybersecurity, Computer Science, or related field",
             "skills": ["SIEM management", "Incident response", "Vulnerability management", "Penetration testing basics", "Security frameworks (ISO 27001)", "Forensics basics", "Risk assessment"],
             "tools": ["Splunk or QRadar", "Nessus/Qualys", "CrowdStrike", "Burp Suite", "Metasploit"],
             "resp_core": ["Monitor and analyze security events from SIEM and EDR platforms", "Lead incident response for security events — detection through resolution", "Conduct regular vulnerability assessments and coordinate remediation", "Perform security assessments of new systems and applications", "Develop and maintain security policies, procedures, and playbooks", "Support compliance audits (ISO 27001, PCI-DSS) and manage findings"],
             "resp_extra": ["Conduct threat intelligence research and brief the team on emerging threats", "Perform penetration testing on web applications and internal networks", "Deliver security awareness training to employees"]},
            {"title": "Full Stack Developer", "degree": "Bachelor's in Computer Science, Software Engineering, or related field",
             "skills": ["React or Angular", "Node.js or Python or Java", "SQL & NoSQL databases", "REST API design", "Docker", "Git", "Testing"],
             "tools": ["VS Code", "Docker", "PostgreSQL", "MongoDB", "GitHub", "Postman"],
             "resp_core": ["Develop end-to-end features spanning frontend UI and backend services", "Design and implement RESTful APIs and database schemas", "Build responsive, accessible web interfaces using modern frameworks", "Write comprehensive tests for both frontend and backend components", "Participate in architecture discussions and contribute to technical decisions", "Deploy and maintain applications using containerized environments"],
             "resp_extra": ["Implement real-time features using WebSockets", "Optimize database queries and implement caching strategies", "Mentor junior developers and contribute to engineering culture"]},
            {"title": "Flutter Developer", "degree": "Bachelor's in Computer Science, Software Engineering, or related field",
             "skills": ["Flutter", "Dart", "State management (BLoC/Riverpod)", "REST APIs", "Firebase", "Git", "Mobile architecture"],
             "tools": ["VS Code", "Android Studio", "Firebase Console", "Postman", "Figma"],
             "resp_core": ["Build cross-platform mobile applications using Flutter framework", "Implement complex UI designs with custom widgets and animations", "Manage application state using BLoC, Riverpod, or Provider patterns", "Integrate with backend APIs, payment services, and third-party SDKs", "Ensure app quality through unit, widget, and integration testing", "Optimize app performance across Android and iOS platforms"],
             "resp_extra": ["Implement platform-specific features using method channels", "Set up and manage CI/CD for mobile app builds and deployments", "Contribute to internal Flutter packages and shared components"]},
            {"title": "Python Developer", "degree": "Bachelor's in Computer Science, Software Engineering, or related field",
             "skills": ["Python", "Django or FastAPI", "PostgreSQL", "REST APIs", "Celery", "Docker", "Git", "Testing (pytest)"],
             "tools": ["PyCharm", "Docker", "PostgreSQL", "Redis", "Postman", "Swagger"],
             "resp_core": ["Develop and maintain Python backend services using Django or FastAPI", "Design RESTful APIs following OpenAPI specifications", "Implement background task processing using Celery and message brokers", "Write clean, well-tested code with comprehensive pytest coverage", "Optimize database queries and implement caching strategies", "Collaborate with frontend developers on API contracts and data models"],
             "resp_extra": ["Build data processing pipelines for analytics and reporting", "Implement webhook integrations with external services", "Contribute to API documentation and developer guides"]},
            {"title": "React Developer", "degree": "Bachelor's in Computer Science, Software Engineering, or related field",
             "skills": ["React.js", "TypeScript", "Redux or Zustand", "REST/GraphQL", "Testing (Jest/RTL)", "CSS-in-JS", "Performance optimization"],
             "tools": ["VS Code", "Chrome DevTools", "Storybook", "Webpack/Vite", "npm/yarn"],
             "resp_core": ["Build complex, interactive web applications using React and TypeScript", "Implement state management solutions for large-scale applications", "Develop reusable, well-documented component libraries", "Optimize application performance — code splitting, memoization, virtual scrolling", "Write comprehensive unit and integration tests", "Collaborate with backend teams on API design and data requirements"],
             "resp_extra": ["Implement SSR/SSG using Next.js for SEO-critical pages", "Build accessible, RTL-compatible interfaces for Arabic users", "Contribute to frontend architecture decisions and technical standards"]},
            {"title": "Business Intelligence Developer", "degree": "Bachelor's in Computer Science, Business Analytics, or related field",
             "skills": ["SQL (expert)", "Power BI or Tableau", "ETL processes", "Data warehousing", "Python", "DAX or MDX", "Business domain knowledge"],
             "tools": ["Power BI", "SQL Server", "SSIS", "Azure Data Factory", "Python"],
             "resp_core": ["Design and develop interactive dashboards and reports in Power BI or Tableau", "Build and maintain ETL pipelines for data warehouse loading", "Write complex SQL for data transformation and business logic", "Collaborate with business stakeholders to translate requirements into analytics solutions", "Implement data quality checks and monitoring within BI pipelines", "Optimize dashboard performance and data refresh schedules"],
             "resp_extra": ["Develop self-service analytics tools for business users", "Implement row-level security and data governance in BI platforms", "Train business users on dashboard navigation and self-service features"]},
            {"title": "Automation Engineer", "degree": "Bachelor's in Electrical Engineering, Computer Engineering, or related field",
             "skills": ["PLC programming (Siemens/Allen Bradley)", "SCADA systems", "HMI design", "Industrial networking", "Instrumentation", "Ladder logic", "Troubleshooting"],
             "tools": ["TIA Portal", "WinCC", "RSLogix", "AutoCAD Electrical", "EPLAN"],
             "resp_core": ["Program and configure PLCs for industrial automation systems", "Design and implement SCADA/HMI interfaces for process monitoring", "Commission automation systems at client sites across Jordan", "Troubleshoot and maintain existing automation installations", "Create technical documentation including wiring diagrams and functional specs", "Collaborate with mechanical and electrical engineers on system integration"],
             "resp_extra": ["Develop standard PLC function blocks for reuse across projects", "Implement industrial network protocols (Modbus, Profinet, EtherNet/IP)", "Support pre-sales activities with technical proposals and system design"]},
        ],
        "mid": [
            {"title": "Senior Software Engineer", "degree": "Bachelor's or Master's in Computer Science, Software Engineering",
             "skills": ["System design", "Microservices architecture", "Cloud platforms", "CI/CD", "Performance optimization", "Technical leadership", "Mentoring"],
             "tools": ["IntelliJ/VS Code", "Docker", "Kubernetes", "AWS/Azure", "Jenkins", "Grafana"],
             "resp_core": ["Lead technical design and architecture for complex software systems", "Mentor junior and mid-level developers through code reviews and pair programming", "Drive engineering best practices — testing, documentation, clean architecture", "Own critical system components and ensure their reliability and scalability", "Collaborate with product management to shape technical roadmap", "Lead incident response for production issues and conduct post-mortems", "Evaluate and introduce new technologies that improve team productivity"],
             "resp_extra": ["Contribute to hiring process — conduct technical interviews and evaluate candidates", "Present at engineering all-hands and knowledge-sharing sessions", "Drive cross-team technical initiatives and standards alignment"]},
            {"title": "Senior Data Analyst", "degree": "Bachelor's or Master's in Statistics, Data Science, or related field",
             "skills": ["Advanced SQL", "Python (pandas, scikit-learn)", "Statistical modeling", "Machine learning basics", "Data storytelling", "Stakeholder management", "Mentoring"],
             "tools": ["Power BI", "Python/Jupyter", "SQL Server", "Tableau", "Databricks"],
             "resp_core": ["Lead analytical projects from scoping through delivery and impact measurement", "Build advanced statistical models for business forecasting and optimization", "Define KPIs and build executive dashboards for C-level stakeholders", "Mentor junior analysts and establish analytical standards and best practices", "Partner with engineering to improve data infrastructure and quality", "Present insights to senior leadership and influence strategic decisions"],
             "resp_extra": ["Evaluate and implement ML models for predictive analytics use cases", "Lead data governance initiatives and data quality improvement programs", "Contribute to the company's data strategy and analytics roadmap"]},
            {"title": "Lead QA Engineer", "degree": "Bachelor's in Computer Science, IT, or related field",
             "skills": ["Test architecture", "Automation frameworks", "Performance testing", "CI/CD integration", "Test strategy", "Team leadership", "Quality metrics"],
             "tools": ["Selenium Grid", "Cypress", "k6/JMeter", "Jenkins", "Allure", "Jira"],
             "resp_core": ["Define and own the QA strategy across multiple product teams", "Architect and maintain scalable test automation frameworks", "Lead performance testing initiatives and establish benchmarks", "Mentor QA engineers and drive skill development within the team", "Establish quality gates in CI/CD pipelines and monitor quality metrics", "Collaborate with engineering leadership on release readiness and quality standards"],
             "resp_extra": ["Evaluate and introduce new testing tools and methodologies", "Drive shift-left testing practices and developer testing culture", "Report on quality trends and risk areas to engineering leadership"]},
            {"title": "Senior Mobile Developer", "degree": "Bachelor's in Computer Science, Software Engineering, or related field",
             "skills": ["Flutter or React Native (expert)", "Native iOS/Android", "App architecture", "Performance optimization", "CI/CD for mobile", "Team leadership", "Code review"],
             "tools": ["Android Studio", "Xcode", "VS Code", "Fastlane", "Firebase", "Bitrise"],
             "resp_core": ["Lead mobile application architecture and technical decisions", "Own the mobile CI/CD pipeline and release management process", "Implement complex features — offline sync, real-time updates, payment integration", "Mentor mobile developers and conduct thorough code reviews", "Optimize app performance — startup time, memory, battery, network usage", "Collaborate with product and design teams on mobile-first experiences"],
             "resp_extra": ["Evaluate emerging mobile technologies (Compose, SwiftUI) for adoption", "Drive mobile security practices — certificate pinning, encryption, obfuscation", "Contribute to mobile architecture documentation and technical standards"]},
            {"title": "Senior Frontend Developer", "degree": "Bachelor's in Computer Science, Software Engineering, or related field",
             "skills": ["React/Angular/Vue (expert)", "TypeScript", "Performance optimization", "Accessibility", "Micro-frontends", "Technical leadership", "System design"],
             "tools": ["VS Code", "Webpack/Vite", "Storybook", "Lighthouse", "Cypress"],
             "resp_core": ["Lead frontend architecture decisions and establish technical standards", "Build and maintain the design system and component library", "Champion web performance — Core Web Vitals, bundle optimization, lazy loading", "Mentor frontend developers through code reviews, pairing, and tech talks", "Implement complex features — real-time collaboration, rich editors, data grids", "Ensure WCAG 2.1 accessibility compliance and RTL (Arabic) support"],
             "resp_extra": ["Evaluate micro-frontend architectures for large-scale applications", "Drive frontend testing strategy — unit, integration, visual regression, E2E", "Contribute to engineering hiring and technical interview processes"]},
            {"title": "Senior DevOps Engineer", "degree": "Bachelor's in Computer Science, IT, or related field",
             "skills": ["Kubernetes (expert)", "Cloud architecture (AWS/Azure)", "Terraform", "Observability", "Security (DevSecOps)", "Cost optimization", "Team leadership"],
             "tools": ["Kubernetes", "Terraform", "Helm", "Prometheus/Grafana", "ArgoCD", "Vault"],
             "resp_core": ["Design and manage production-grade Kubernetes infrastructure", "Architect CI/CD platforms serving multiple development teams", "Implement comprehensive observability — metrics, logging, tracing, alerting", "Drive DevSecOps practices — security scanning, secrets management, compliance", "Optimize cloud spending through right-sizing, reserved instances, and spot usage", "Mentor DevOps engineers and establish operational standards and runbooks"],
             "resp_extra": ["Lead disaster recovery planning, testing, and documentation", "Evaluate and adopt GitOps practices using ArgoCD or Flux", "Drive platform engineering initiatives to improve developer experience"]},
            {"title": "SCADA / Automation Engineer", "degree": "Bachelor's in Electrical, Control, or Mechatronics Engineering",
             "skills": ["PLC programming (advanced)", "SCADA systems", "DCS", "Industrial protocols", "System integration", "Project management", "Troubleshooting"],
             "tools": ["Siemens TIA Portal", "WinCC", "Allen Bradley Studio 5000", "EPLAN", "AutoCAD"],
             "resp_core": ["Lead design and implementation of industrial automation and SCADA systems", "Manage automation projects from requirements through commissioning", "Develop complex PLC programs for process control and safety systems", "Configure and deploy SCADA/HMI systems for real-time process monitoring", "Commission systems at industrial sites across Jordan and the region", "Mentor junior automation engineers and review their technical deliverables"],
             "resp_extra": ["Evaluate emerging IIoT and Industry 4.0 technologies for adoption", "Develop standardized automation libraries and templates for project efficiency", "Support business development with technical proposals and cost estimates"]},
            {"title": "Senior Network Engineer", "degree": "Bachelor's in Network Engineering, Computer Science, or related field",
             "skills": ["Cisco/Juniper (advanced)", "SD-WAN", "Network security", "Cloud networking", "Capacity planning", "Vendor management", "Team leadership"],
             "tools": ["Cisco ISE", "Palo Alto", "SolarWinds", "Wireshark", "Ansible"],
             "resp_core": ["Design and architect enterprise network solutions — LAN, WAN, data center", "Lead network security initiatives — firewalls, IDS/IPS, zero trust", "Plan and manage SD-WAN deployments across branch offices", "Mentor network engineers and establish operational standards", "Manage vendor relationships with telecom providers and equipment suppliers", "Lead capacity planning and network infrastructure roadmap"],
             "resp_extra": ["Design cloud networking architectures (AWS VPC, Azure Virtual Networks)", "Implement network automation using Ansible and Python", "Lead network-related aspects of disaster recovery and business continuity"]},
        ],
    },
    "business_finance": {
        "entry": [
            {"title": "Accountant", "degree": "Bachelor's in Accounting or Finance",
             "skills": ["Accounting principles (IFRS)", "Excel", "Financial statements", "Reconciliation", "Attention to detail", "Arabic and English"],
             "tools": ["Microsoft Excel", "SAP", "Oracle Financials", "QuickBooks"],
             "resp_core": ["Process accounts payable and receivable transactions accurately", "Prepare journal entries and assist with month-end closing", "Reconcile bank statements and general ledger accounts", "Maintain organized financial records — both digital and physical", "Assist with preparation of monthly and annual financial reports", "Support internal and external audit processes with documentation"],
             "resp_extra": ["Help with petty cash management and expense report processing", "Assist with VAT calculations and tax filing per Jordanian regulations", "Learn and apply IFRS standards under supervision of senior accountants"]},
            {"title": "Finance Assistant", "degree": "Bachelor's in Finance, Accounting, or Business Administration",
             "skills": ["Financial analysis basics", "Excel", "Budgeting", "Financial reporting", "Communication", "Organizational skills"],
             "tools": ["Excel", "SAP", "PowerPoint", "ERP systems"],
             "resp_core": ["Assist the finance team with daily operational tasks and data entry", "Prepare financial schedules and supporting documentation", "Help track budget expenditures against approved budgets", "Compile data for monthly financial reports and presentations", "Process vendor invoices and employee reimbursements", "Maintain filing systems for financial documents and contracts"],
             "resp_extra": ["Assist with cash flow monitoring and forecasting", "Support preparation of financial presentations for management", "Help coordinate with banks on routine treasury operations"]},
            {"title": "Marketing Assistant", "degree": "Bachelor's in Marketing, Business Administration, or Communications",
             "skills": ["Social media management", "Content creation", "Basic graphic design", "Market research", "Communication", "Creativity"],
             "tools": ["Canva", "Hootsuite", "Google Analytics", "Mailchimp", "Microsoft Office"],
             "resp_core": ["Assist in managing company social media accounts and content calendars", "Create engaging content for social media, newsletters, and website", "Support marketing campaigns — coordinate logistics, track performance", "Conduct basic market research and compile competitor analysis reports", "Help organize company events, trade shows, and promotional activities", "Maintain marketing materials inventory and brand asset library"],
             "resp_extra": ["Assist with email marketing campaign setup and reporting", "Help coordinate with external agencies — PR, media, and advertising", "Track marketing expenses against approved campaign budgets"]},
            {"title": "HR Assistant", "degree": "Bachelor's in Human Resources, Business Administration, or related field",
             "skills": ["HR fundamentals", "Labor law basics", "Recruitment support", "Employee records", "Communication", "Confidentiality"],
             "tools": ["HRIS systems", "Microsoft Office", "LinkedIn Recruiter", "BambooHR"],
             "resp_core": ["Assist with recruitment activities — post jobs, screen CVs, schedule interviews", "Maintain employee records and HR database with accuracy", "Support new employee onboarding — document collection, orientation scheduling", "Help process attendance, leave requests, and payroll inputs", "Respond to employee inquiries on HR policies and procedures", "Assist with organizing training sessions and company events"],
             "resp_extra": ["Support Jordanian Social Security Corporation reporting and compliance", "Help prepare HR reports — turnover, headcount, recruitment metrics", "Assist with employee engagement surveys and analysis"]},
            {"title": "Sales Representative", "degree": "Bachelor's in Business, Marketing, or related field",
             "skills": ["Sales techniques", "Customer relationship management", "Communication", "Negotiation", "Target-driven mindset", "Arabic and English"],
             "tools": ["Salesforce or CRM", "Microsoft Office", "LinkedIn Sales Navigator"],
             "resp_core": ["Identify and pursue new business opportunities through cold calling and networking", "Build and maintain relationships with prospective and existing clients", "Present products/services to clients and negotiate terms", "Achieve monthly and quarterly sales targets", "Prepare sales proposals, quotations, and contracts", "Maintain accurate records of all sales activities in CRM"],
             "resp_extra": ["Attend industry events and trade shows to generate leads", "Gather market intelligence and report on competitor activities", "Collaborate with marketing team on lead generation campaigns"]},
            {"title": "Procurement Assistant", "degree": "Bachelor's in Business Administration, Supply Chain, or related field",
             "skills": ["Procurement basics", "Vendor management", "Purchase orders", "Negotiation", "Excel", "Organizational skills"],
             "tools": ["SAP MM", "Oracle Procurement", "Microsoft Excel"],
             "resp_core": ["Assist with preparing and processing purchase orders", "Coordinate with vendors on delivery schedules and specifications", "Maintain vendor database and procurement documentation", "Compare quotations and assist with vendor selection", "Track order status and follow up on delayed deliveries", "Support inventory management and stock level monitoring"],
             "resp_extra": ["Help with vendor performance evaluation and reporting", "Assist with contract management and renewal tracking", "Support procurement compliance with company policies"]},
            {"title": "Logistics Coordinator", "degree": "Bachelor's in Business Administration, Supply Chain, or Logistics",
             "skills": ["Logistics operations", "Inventory management", "Excel", "Communication", "Problem-solving", "Organizational skills"],
             "tools": ["WMS systems", "SAP", "Microsoft Excel", "Google Maps/routing"],
             "resp_core": ["Coordinate daily logistics operations — shipments, deliveries, and pickups", "Track shipments and update stakeholders on delivery status", "Maintain inventory records and coordinate stock replenishment", "Prepare shipping documentation — customs forms, packing lists, BOLs", "Coordinate with carriers and freight forwarders for optimal routing", "Monitor logistics costs and flag discrepancies to management"],
             "resp_extra": ["Assist with warehouse organization and space optimization", "Help analyze logistics data to identify efficiency improvements", "Support import/export documentation per Jordanian customs regulations"]},
            {"title": "Customer Service Representative", "degree": "Bachelor's or Diploma in any field",
             "skills": ["Customer service", "Communication (Arabic and English)", "Problem-solving", "Patience", "CRM systems", "Active listening"],
             "tools": ["Zendesk", "Salesforce Service Cloud", "Microsoft Teams", "Phone systems"],
             "resp_core": ["Handle customer inquiries via phone, email, and chat professionally", "Resolve customer complaints and escalate complex issues appropriately", "Process customer requests — account changes, orders, returns", "Maintain accurate customer records in CRM system", "Meet quality and performance targets — response time, resolution rate, CSAT", "Identify recurring issues and suggest process improvements"],
             "resp_extra": ["Assist with customer onboarding and product education", "Support Arabic and English customer communication channels", "Participate in quality assurance reviews and coaching sessions"]},
            {"title": "Business Administration Trainee", "degree": "Bachelor's in Business Administration or related field",
             "skills": ["Business fundamentals", "Excel", "Communication", "Analytical thinking", "Teamwork", "Eagerness to learn"],
             "tools": ["Microsoft Office Suite", "ERP systems (exposure)", "Presentation tools"],
             "resp_core": ["Rotate across departments — finance, HR, operations, marketing — during the program", "Complete structured assignments and present findings to management", "Shadow experienced professionals and learn business operations firsthand", "Assist with data analysis, report preparation, and administrative tasks", "Attend training sessions on company policies, industry knowledge, and soft skills", "Deliver a capstone project at the end of the training program"],
             "resp_extra": ["Participate in cross-functional projects and team initiatives", "Contribute fresh ideas and perspectives in department meetings", "Build a professional network within the organization"]},
            {"title": "Banking Operations Clerk", "degree": "Bachelor's in Finance, Accounting, Business Administration, or related field",
             "skills": ["Banking operations", "Transaction processing", "Attention to detail", "Compliance awareness", "Customer service", "Arabic and English"],
             "tools": ["Core banking systems", "Microsoft Excel", "Document management systems"],
             "resp_core": ["Process banking transactions — deposits, withdrawals, transfers — accurately and efficiently", "Verify customer documentation for account opening and KYC compliance", "Handle cash transactions and maintain balanced cash drawers", "Assist customers with account inquiries, balance checks, and statement requests", "Ensure compliance with Central Bank of Jordan (CBJ) regulations and internal policies", "Report suspicious transactions in accordance with Anti-Money Laundering (AML) procedures"],
             "resp_extra": ["Cross-sell bank products and services to walk-in customers", "Assist with end-of-day reconciliation and branch closing procedures", "Support digitization initiatives — encourage customers to use mobile and online banking"]},
            {"title": "Audit Trainee", "degree": "Bachelor's in Accounting, Finance, or related field",
             "skills": ["Auditing basics", "IFRS knowledge", "Excel", "Analytical skills", "Attention to detail", "Communication"],
             "tools": ["Excel", "Audit software", "SAP", "Microsoft Word"],
             "resp_core": ["Assist audit team in executing audit procedures and testing internal controls", "Prepare working papers and document audit findings", "Test transactions and account balances for accuracy and compliance", "Verify adherence to company policies and regulatory requirements", "Support preparation of audit reports and management letters", "Learn and apply International Standards on Auditing (ISA) under supervision"],
             "resp_extra": ["Assist with inventory counts and physical verification procedures", "Help evaluate effectiveness of risk management processes", "Support SOX compliance testing for relevant engagements"]},
            {"title": "Credit Analyst Trainee", "degree": "Bachelor's in Finance, Accounting, Economics, or related field",
             "skills": ["Financial analysis basics", "Credit assessment", "Excel", "Financial statements reading", "Analytical thinking", "Communication"],
             "tools": ["Excel", "Core banking systems", "Bloomberg basics", "Financial databases"],
             "resp_core": ["Assist in evaluating creditworthiness of loan applicants — individuals and businesses", "Analyze financial statements, income documents, and collateral valuations", "Prepare credit reports and recommendations under senior analyst guidance", "Review loan documentation for completeness and compliance", "Monitor existing loan portfolios for early warning signs of default", "Learn Central Bank of Jordan credit regulations and internal lending policies"],
             "resp_extra": ["Assist with industry and sector research for credit assessment", "Support data collection for credit scoring model development", "Help prepare management reports on portfolio quality and trends"]},
            {"title": "Compliance Assistant", "degree": "Bachelor's in Law, Finance, Business Administration, or related field",
             "skills": ["Regulatory awareness", "AML/KYC basics", "Research skills", "Attention to detail", "Communication", "Ethics"],
             "tools": ["Compliance monitoring systems", "Microsoft Office", "Regulatory databases"],
             "resp_core": ["Assist the compliance team with monitoring regulatory changes and updates", "Support KYC (Know Your Customer) verification and documentation review", "Help maintain compliance records and reporting templates", "Assist with preparing regulatory filings for Central Bank of Jordan", "Support internal compliance training programs and awareness campaigns", "Review transactions flagged by monitoring systems under supervision"],
             "resp_extra": ["Help conduct compliance risk assessments", "Assist with preparation for regulatory inspections and audits", "Monitor industry publications for compliance-relevant developments"]},
            {"title": "Supply Chain Coordinator", "degree": "Bachelor's in Business Administration, Supply Chain, or Industrial Engineering",
             "skills": ["Supply chain fundamentals", "Inventory management", "Excel", "Vendor coordination", "Analytical skills", "Communication"],
             "tools": ["SAP SCM", "Excel", "WMS systems", "ERP modules"],
             "resp_core": ["Coordinate supply chain activities from procurement to delivery", "Monitor inventory levels and trigger replenishment orders", "Track supplier performance metrics — delivery time, quality, compliance", "Prepare supply chain reports and assist with demand forecasting", "Coordinate with warehousing, logistics, and procurement teams", "Maintain supply chain documentation and standard operating procedures"],
             "resp_extra": ["Assist with supplier onboarding and qualification processes", "Help analyze supply chain costs and identify savings opportunities", "Support implementation of supply chain improvement initiatives"]},
            {"title": "Operations Assistant", "degree": "Bachelor's in Business Administration or related field",
             "skills": ["Operations fundamentals", "Process documentation", "Excel", "Communication", "Organizational skills", "Problem-solving"],
             "tools": ["Microsoft Office", "ERP systems", "Visio or Lucidchart"],
             "resp_core": ["Support daily operations across departments with administrative and analytical tasks", "Help document standard operating procedures and process workflows", "Collect and compile operational data for management reporting", "Coordinate with internal teams to ensure smooth process execution", "Assist with quality control checks and compliance monitoring", "Support project coordination and meeting logistics"],
             "resp_extra": ["Help identify process improvement opportunities", "Assist with new system implementations and user acceptance testing", "Support change management activities during organizational transitions"]},
            {"title": "Administrative Assistant", "degree": "Bachelor's or Diploma in Business Administration or related field",
             "skills": ["Office administration", "Calendar management", "Communication (Arabic and English)", "Filing and records", "Multitasking", "Professionalism"],
             "tools": ["Microsoft Office", "Outlook", "Document management systems"],
             "resp_core": ["Manage executive calendars, meetings, and travel arrangements", "Prepare correspondence, memos, and reports in Arabic and English", "Handle incoming calls and emails, routing to appropriate departments", "Organize and maintain physical and electronic filing systems", "Coordinate office supplies, maintenance, and facility needs", "Support meeting logistics — room booking, agendas, minutes"],
             "resp_extra": ["Assist with event planning and coordination", "Help prepare presentations and reports for management", "Support onboarding logistics for new employees"]},
            {"title": "Teller / Branch Operations", "degree": "Bachelor's in Finance, Business Administration, or related field",
             "skills": ["Cash handling", "Banking operations", "Customer service", "Attention to detail", "Compliance awareness", "Arabic and English"],
             "tools": ["Core banking systems", "Cash counting machines", "POS terminals"],
             "resp_core": ["Process customer transactions — deposits, withdrawals, transfers, currency exchange", "Verify customer identity and documentation per KYC/AML regulations", "Maintain accurate cash drawer balances and perform daily reconciliation", "Cross-sell bank products — savings accounts, credit cards, online banking", "Handle customer inquiries about accounts, services, and fee structures", "Ensure compliance with CBJ (Central Bank of Jordan) regulations and internal procedures"],
             "resp_extra": ["Assist branch manager with daily operations reports", "Support customers in using ATMs, online banking, and mobile apps", "Participate in branch security procedures and cash vault management"]},
            {"title": "Accounts Payable Clerk", "degree": "Bachelor's in Accounting or Finance",
             "skills": ["Invoice processing", "Reconciliation", "Excel", "Attention to detail", "ERP systems", "Communication"],
             "tools": ["SAP", "Oracle", "Excel", "Document scanners"],
             "resp_core": ["Process vendor invoices — verify accuracy, obtain approvals, enter into ERP", "Match purchase orders, receipts, and invoices (3-way matching)", "Prepare and process payment runs — checks, wire transfers, ACH", "Reconcile vendor statements and resolve payment discrepancies", "Maintain organized AP records and support month-end closing", "Respond to vendor inquiries regarding payment status"],
             "resp_extra": ["Assist with expense report processing and policy compliance checks", "Help with 1099/tax withholding documentation for vendors", "Support AP process improvement and automation initiatives"]},
            {"title": "Payroll Assistant", "degree": "Bachelor's in Accounting, HR, or Business Administration",
             "skills": ["Payroll processing", "Labor law basics", "Excel", "HRIS systems", "Attention to detail", "Confidentiality"],
             "tools": ["Payroll software", "HRIS", "Excel", "Social Security systems"],
             "resp_core": ["Assist with monthly payroll processing for all employees", "Collect and verify attendance, overtime, and leave data", "Calculate salaries, deductions, and benefits per Jordanian Labor Law", "Process Jordanian Social Security Corporation contributions", "Maintain payroll records and employee compensation files", "Distribute pay slips and respond to employee payroll inquiries"],
             "resp_extra": ["Assist with year-end tax calculations and reporting", "Help with benefits enrollment and changes processing", "Support payroll system updates and testing"]},
            {"title": "Trade Finance Trainee", "degree": "Bachelor's in Finance, Banking, Economics, or related field",
             "skills": ["Trade finance basics (LC, BG)", "International trade", "Documentation", "Analytical skills", "Communication", "Compliance awareness"],
             "tools": ["SWIFT messaging", "Core banking systems", "Excel"],
             "resp_core": ["Assist with processing Letters of Credit (LC), Bank Guarantees (BG), and documentary collections", "Review trade finance documentation for compliance with UCP 600 and ISBP rules", "Help verify shipping documents — bills of lading, invoices, certificates of origin", "Support anti-money laundering (AML) screening for trade transactions", "Maintain trade finance records and filing systems", "Learn Central Bank of Jordan regulations applicable to trade finance"],
             "resp_extra": ["Assist with customer communication regarding trade finance inquiries", "Help prepare management reports on trade finance volumes and revenue", "Support system testing for trade finance platform upgrades"]},
            {"title": "Investment Banking Intern", "degree": "Bachelor's in Finance, Economics, or Accounting",
             "skills": ["Financial modeling basics", "Excel (advanced)", "Financial statements analysis", "Valuation concepts", "Research skills", "Communication"],
             "tools": ["Excel", "Bloomberg Terminal", "PowerPoint", "Capital IQ"],
             "resp_core": ["Assist with financial modeling and valuation analysis for M&A and capital markets transactions", "Prepare pitch books, information memoranda, and client presentations", "Conduct industry research and competitive analysis", "Compile market data and financial metrics from various sources", "Support due diligence processes with data collection and analysis", "Attend client meetings and internal strategy sessions to learn"],
             "resp_extra": ["Help maintain deal pipeline databases and CRM records", "Assist with preparing materials for investment committee presentations", "Research Amman Stock Exchange listed companies and sector trends"]},
            {"title": "Insurance Operations Trainee", "degree": "Bachelor's in Finance, Business Administration, or Actuarial Science",
             "skills": ["Insurance fundamentals", "Claims processing basics", "Customer service", "Attention to detail", "Arabic and English", "Data entry"],
             "tools": ["Insurance management systems", "Microsoft Office", "CRM"],
             "resp_core": ["Assist with policy issuance, endorsements, and renewals", "Support claims intake and documentation processes", "Help verify customer information and policy documentation", "Learn underwriting basics under supervision of senior staff", "Assist with customer inquiries about coverage, premiums, and claims status", "Maintain organized files for policies and claims records"],
             "resp_extra": ["Help compile data for actuarial and statistical analysis", "Assist with regulatory reporting for Insurance Commission", "Support digitization of paper-based policy records"]},
            {"title": "Digital Marketing Assistant", "degree": "Bachelor's in Marketing, Business, or Communications",
             "skills": ["Social media marketing", "SEO basics", "Content creation", "Google Ads basics", "Analytics", "Creativity"],
             "tools": ["Google Analytics", "Google Ads", "Meta Business Suite", "Canva", "Hootsuite"],
             "resp_core": ["Manage and create content for company social media channels", "Assist with setting up and monitoring digital advertising campaigns", "Track campaign performance metrics and compile weekly reports", "Help optimize website content for SEO", "Coordinate with designers on creative assets for campaigns", "Monitor brand mentions and engage with audience on social platforms"],
             "resp_extra": ["Assist with email marketing campaigns and A/B testing", "Help manage influencer partnerships and sponsored content", "Support website updates and landing page creation"]},
            {"title": "Treasury Operations Trainee", "degree": "Bachelor's in Finance, Accounting, or Economics",
             "skills": ["Treasury basics", "Cash management", "Financial markets knowledge", "Excel", "Analytical skills", "Attention to detail"],
             "tools": ["Treasury management systems", "Bloomberg", "Excel", "Core banking systems"],
             "resp_core": ["Assist the treasury team with daily cash management and positioning", "Help prepare daily cash flow reports and liquidity forecasts", "Support FX transaction processing and documentation", "Assist with bank relationship management and account maintenance", "Help monitor compliance with Central Bank of Jordan treasury regulations", "Maintain treasury records and reconcile nostro accounts"],
             "resp_extra": ["Assist with money market transaction processing", "Help prepare treasury performance reports for management", "Support implementation of treasury system upgrades"]},
            {"title": "Corporate Banking Trainee", "degree": "Bachelor's in Finance, Banking, or Business Administration",
             "skills": ["Corporate banking basics", "Financial analysis", "Credit assessment", "Relationship management", "Communication", "Excel"],
             "tools": ["Core banking systems", "Excel", "CRM", "Bloomberg"],
             "resp_core": ["Assist relationship managers in servicing corporate banking clients", "Help prepare credit proposals and financial analysis summaries", "Support client onboarding — documentation, KYC, account setup", "Assist with monitoring corporate loan portfolios", "Prepare materials for client meetings and presentations", "Learn CBJ regulations on corporate lending and compliance requirements"],
             "resp_extra": ["Help research industry sectors and prepare sector analysis briefs", "Assist with cross-selling treasury, trade finance, and cash management products", "Support preparation of management reports on portfolio performance"]},
            {"title": "Risk Management Trainee", "degree": "Bachelor's in Finance, Mathematics, Statistics, or related field",
             "skills": ["Risk management basics", "Statistical analysis", "Excel", "Regulatory knowledge", "Analytical thinking", "Communication"],
             "tools": ["Excel", "Risk management systems", "SAS or R basics", "Bloomberg"],
             "resp_core": ["Assist the risk management team with data collection and analysis", "Help monitor key risk indicators and prepare risk dashboards", "Support credit risk assessment processes and documentation", "Assist with regulatory reporting for Central Bank of Jordan requirements", "Help maintain the risk register and risk policy documentation", "Learn and apply Basel III/IV frameworks under supervision"],
             "resp_extra": ["Assist with stress testing and scenario analysis", "Help collect data for operational risk event tracking", "Support risk model validation and backtesting processes"]},
            {"title": "Tax Assistant", "degree": "Bachelor's in Accounting or Finance",
             "skills": ["Jordanian tax law", "Tax return preparation", "Excel", "IFRS basics", "Attention to detail", "Research skills"],
             "tools": ["Tax preparation software", "Excel", "ISTD portal", "ERP systems"],
             "resp_core": ["Assist with preparing corporate tax returns per Jordanian Income Tax Law", "Help calculate monthly VAT obligations and prepare VAT returns", "Support tax provision calculations for financial reporting", "Maintain tax records and documentation for audit readiness", "Research tax regulations and rulings relevant to the company", "Assist with tax compliance calendar and deadline management"],
             "resp_extra": ["Help with transfer pricing documentation where applicable", "Assist with responding to tax authority inquiries and assessments", "Support withholding tax calculations on vendor payments"]},
            {"title": "Financial Planning Trainee", "degree": "Bachelor's in Finance, Accounting, or Economics",
             "skills": ["Financial planning basics", "Budgeting", "Excel (advanced)", "Financial modeling intro", "Analytical skills", "Communication"],
             "tools": ["Excel", "Hyperion/Anaplan", "PowerPoint", "ERP systems"],
             "resp_core": ["Assist the FP&A team with annual budgeting and quarterly forecasting processes", "Help prepare variance analysis reports — budget vs. actual", "Compile financial data from various departments for consolidation", "Assist with preparing management presentations and board reports", "Help maintain financial models and planning templates", "Support ad-hoc financial analysis requests from business leaders"],
             "resp_extra": ["Assist with developing KPI dashboards for management", "Help research industry benchmarks and competitive intelligence", "Support scenario modeling for strategic initiatives"]},
            {"title": "Loan Processing Officer", "degree": "Bachelor's in Finance, Banking, or Business Administration",
             "skills": ["Loan processing", "Documentation verification", "Credit policy knowledge", "Customer service", "Attention to detail", "Compliance"],
             "tools": ["Loan origination systems", "Core banking systems", "Excel", "Document management"],
             "resp_core": ["Process loan applications — verify documentation, assess completeness", "Coordinate with credit analysts and underwriters for loan approval workflow", "Prepare loan documentation packages for disbursement", "Ensure compliance with CBJ lending regulations and internal policies", "Communicate with applicants on application status and requirements", "Maintain loan processing records and SLA tracking"],
             "resp_extra": ["Assist with loan restructuring and modification documentation", "Help monitor processing turnaround times and identify bottlenecks", "Support system testing for loan processing platform upgrades"]},
            {"title": "Branch Customer Service Officer", "degree": "Bachelor's in Business, Finance, or related field",
             "skills": ["Customer service excellence", "Banking products knowledge", "Communication (Arabic and English)", "Problem resolution", "Sales skills", "Compliance"],
             "tools": ["Core banking systems", "CRM", "Queue management systems"],
             "resp_core": ["Serve as primary point of contact for branch walk-in customers", "Open new accounts, process service requests, and handle customer complaints", "Promote bank products and services — deposits, cards, digital banking", "Ensure customer interactions comply with KYC/AML regulations", "Maintain high customer satisfaction scores and service quality standards", "Support branch operations during peak periods"],
             "resp_extra": ["Assist with customer onboarding for digital banking channels", "Help organize customer appreciation events and community outreach", "Support branch manager with customer feedback analysis and reporting"]},
            {"title": "Internal Communications Assistant", "degree": "Bachelor's in Communications, PR, Marketing, or related field",
             "skills": ["Corporate communications", "Content writing (Arabic and English)", "Event coordination", "Design basics", "Social media", "Organizational skills"],
             "tools": ["Microsoft Office", "SharePoint", "Canva", "Email marketing tools"],
             "resp_core": ["Assist with creating internal communications — newsletters, announcements, intranet content", "Help coordinate company events — town halls, team building, celebrations", "Maintain the company intranet with fresh, engaging content", "Support employer branding initiatives on social media and career pages", "Help prepare presentation materials for company meetings and events", "Coordinate with departments to gather news and updates for internal channels"],
             "resp_extra": ["Assist with employee engagement surveys and analysis", "Help create visual content — infographics, posters, digital signage", "Support CSR and community engagement communications"]},
            {"title": "Office Manager Trainee", "degree": "Bachelor's in Business Administration or related field",
             "skills": ["Office management", "Vendor management", "Budgeting basics", "Communication", "Organizational skills", "Problem-solving"],
             "tools": ["Microsoft Office", "Facility management systems", "Procurement tools"],
             "resp_core": ["Assist with managing day-to-day office operations and facility needs", "Help coordinate with vendors — cleaning, maintenance, office supplies, catering", "Support budget tracking for office expenses and facilities", "Assist with space planning, workstation setup, and office moves", "Help manage conference room scheduling and AV equipment", "Support reception and front-desk operations during peak times"],
             "resp_extra": ["Assist with implementing green office and sustainability initiatives", "Help coordinate health and safety compliance activities", "Support office renovation and improvement projects"]},
            {"title": "Business Development Trainee", "degree": "Bachelor's in Business, Marketing, Finance, or related field",
             "skills": ["Market research", "Sales fundamentals", "Communication", "Presentation skills", "CRM basics", "Analytical thinking"],
             "tools": ["Salesforce/CRM", "LinkedIn", "PowerPoint", "Excel"],
             "resp_core": ["Research and identify potential business opportunities and market segments", "Assist with preparing proposals, pitch decks, and RFP responses", "Support senior BD managers in client meetings and relationship management", "Help maintain CRM database and pipeline tracking", "Compile competitive intelligence and market analysis reports", "Attend industry events and networking functions to build contacts"],
             "resp_extra": ["Assist with developing partnership and channel strategies", "Help analyze sales data to identify trends and opportunities", "Support cross-selling initiatives across company service lines"]},
            {"title": "Accounts Receivable Clerk", "degree": "Bachelor's in Accounting or Finance",
             "skills": ["Accounts receivable", "Invoicing", "Collections", "Reconciliation", "Excel", "Communication"],
             "tools": ["ERP systems", "Excel", "CRM", "Email"],
             "resp_core": ["Generate and send customer invoices accurately and on time", "Track accounts receivable aging and follow up on overdue payments", "Apply customer payments and reconcile AR ledger accounts", "Investigate and resolve billing discrepancies with customers", "Prepare AR reports — aging analysis, collection rates, write-offs", "Maintain customer account records and credit documentation"],
             "resp_extra": ["Assist with month-end AR closing and reporting", "Help assess customer credit limits and payment terms", "Support implementation of automated invoicing and payment systems"]},
            {"title": "Budget Analyst Trainee", "degree": "Bachelor's in Finance, Accounting, Economics, or related field",
             "skills": ["Budgeting", "Financial analysis", "Excel (advanced)", "Variance analysis", "Communication", "Analytical thinking"],
             "tools": ["Excel", "Budget management systems", "ERP", "PowerPoint"],
             "resp_core": ["Assist with preparing annual operating budgets across departments", "Help track budget execution and prepare variance analysis reports", "Compile budget data and coordinate with department heads for inputs", "Support quarterly budget review and forecasting processes", "Help prepare budget presentations for management review", "Maintain budget documentation and approval records"],
             "resp_extra": ["Assist with capital expenditure budget tracking", "Help develop budget templates and improve budgeting processes", "Support ad-hoc financial analysis for strategic planning"]},
            {"title": "Cost Accountant Trainee", "degree": "Bachelor's in Accounting or Finance",
             "skills": ["Cost accounting", "Manufacturing costs", "Excel", "Variance analysis", "Inventory valuation", "Attention to detail"],
             "tools": ["ERP (SAP/Oracle)", "Excel", "Cost accounting modules"],
             "resp_core": ["Assist with calculating product costs — materials, labor, overhead", "Help prepare cost of goods sold (COGS) reports and analysis", "Support inventory valuation and reconciliation processes", "Assist with standard cost development and variance analysis", "Help monitor manufacturing efficiency metrics", "Maintain cost accounting records and support month-end closing"],
             "resp_extra": ["Assist with profitability analysis by product line or customer", "Help with annual standard cost rate calculations", "Support process improvement initiatives to reduce production costs"]},
            {"title": "Facilities Coordinator", "degree": "Bachelor's or Diploma in Business Administration, Engineering, or related field",
             "skills": ["Facility management", "Vendor coordination", "Health and safety basics", "Budgeting", "Communication", "Problem-solving"],
             "tools": ["Facility management software", "Excel", "AutoCAD basics", "Procurement systems"],
             "resp_core": ["Coordinate building maintenance activities — HVAC, electrical, plumbing", "Manage relationships with facility service vendors — cleaning, security, maintenance", "Process work orders and track completion within service level agreements", "Help ensure compliance with health, safety, and fire regulations", "Support space planning and office layout optimization", "Monitor facility-related expenses and report against budget"],
             "resp_extra": ["Assist with sustainability initiatives — energy efficiency, waste reduction", "Help coordinate office relocation and renovation projects", "Support emergency preparedness planning and drill coordination"]},
            {"title": "Regulatory Compliance Trainee", "degree": "Bachelor's in Law, Finance, or Business Administration",
             "skills": ["Regulatory research", "Compliance fundamentals", "AML/KYC", "Report writing", "Attention to detail", "Communication"],
             "tools": ["Compliance monitoring systems", "Legal databases", "Microsoft Office"],
             "resp_core": ["Monitor regulatory developments from CBJ, JSC, and other Jordanian regulators", "Assist with preparing regulatory filings and compliance reports", "Help conduct periodic compliance reviews and testing", "Support AML/CFT monitoring and suspicious transaction reporting", "Assist with updating compliance policies and procedures", "Help coordinate regulatory examination preparation"],
             "resp_extra": ["Research international regulatory trends relevant to Jordan", "Assist with compliance risk assessment updates", "Support compliance training program development and delivery"]},
        ],
        "junior": [
            {"title": "Accountant", "degree": "Bachelor's in Accounting; CPA or ACCA progress preferred",
             "skills": ["IFRS", "Financial statements", "Tax compliance", "Advanced Excel", "ERP systems", "Reconciliation", "Analytical skills"],
             "tools": ["SAP", "Oracle Financials", "Excel", "Tax software"],
             "resp_core": ["Prepare monthly, quarterly, and annual financial statements per IFRS", "Manage full-cycle accounts payable and receivable processes", "Perform bank and general ledger reconciliations", "Calculate and file VAT and income tax per Jordanian regulations", "Support internal and external audit processes", "Prepare journal entries, accruals, and adjustments for month-end closing", "Analyze financial data and prepare variance reports for management"],
             "resp_extra": ["Assist with budgeting and forecasting processes", "Help implement internal controls and process improvements", "Support financial system upgrades and testing"]},
            {"title": "Financial Analyst", "degree": "Bachelor's in Finance, Economics, or Accounting",
             "skills": ["Financial modeling", "Valuation", "Advanced Excel", "Financial statements analysis", "Budgeting and forecasting", "Presentation skills", "Business acumen"],
             "tools": ["Excel", "Bloomberg", "Power BI", "PowerPoint", "Capital IQ"],
             "resp_core": ["Build and maintain financial models for budgeting, forecasting, and valuation", "Prepare monthly financial analysis packages for senior management", "Conduct variance analysis and identify key business performance drivers", "Support investment evaluation and capital allocation decisions", "Prepare presentations for board meetings and investor relations", "Analyze market trends, competitive dynamics, and industry developments"],
             "resp_extra": ["Support M&A due diligence and deal structuring", "Develop scenario analyses for strategic planning", "Help build automated reporting dashboards"]},
            {"title": "Marketing Specialist", "degree": "Bachelor's in Marketing, Business, or Communications",
             "skills": ["Digital marketing", "Campaign management", "Analytics", "Content strategy", "Brand management", "Budget management", "Communication"],
             "tools": ["Google Analytics", "Google Ads", "Meta Business Suite", "HubSpot", "Canva"],
             "resp_core": ["Plan and execute multi-channel marketing campaigns — digital, social, email, events", "Manage social media presence and content strategy", "Track campaign performance using analytics tools and optimize ROI", "Manage marketing budget allocations across channels", "Coordinate with external agencies — creative, PR, media buying", "Develop marketing materials and ensure brand consistency"],
             "resp_extra": ["Conduct market research and customer segmentation analysis", "Manage influencer partnerships and sponsorship programs", "Support product launch campaigns and go-to-market strategies"]},
            {"title": "HR Officer", "degree": "Bachelor's in Human Resources, Business Administration, or related field",
             "skills": ["Jordanian Labor Law", "Recruitment", "Employee relations", "HRIS management", "Performance management", "Training coordination", "Communication"],
             "tools": ["BambooHR or similar HRIS", "LinkedIn Recruiter", "Microsoft Office", "Assessment tools"],
             "resp_core": ["Manage full recruitment cycle — job posting, screening, interviewing, offer negotiation", "Administer employee onboarding and offboarding processes", "Handle employee relations issues and provide guidance on HR policies", "Process payroll inputs — attendance, leave, overtime, deductions", "Ensure compliance with Jordanian Labor Law and Social Security requirements", "Coordinate training and development programs"],
             "resp_extra": ["Support performance management cycle — goal setting, reviews, calibration", "Help develop and update HR policies and employee handbook", "Prepare HR reports — turnover, time-to-hire, training hours, diversity"]},
            {"title": "Sales Officer", "degree": "Bachelor's in Business, Marketing, or related field",
             "skills": ["B2B sales", "Account management", "Negotiation", "Pipeline management", "CRM", "Market analysis", "Presentation skills"],
             "tools": ["Salesforce", "Microsoft Office", "LinkedIn Sales Navigator", "Zoom"],
             "resp_core": ["Manage a portfolio of client accounts and develop growth plans", "Prospect and acquire new business through targeted outreach", "Prepare and deliver compelling sales presentations and proposals", "Negotiate contracts and close deals within approved authority levels", "Maintain accurate pipeline data in CRM and provide sales forecasts", "Achieve and exceed quarterly and annual revenue targets"],
             "resp_extra": ["Identify cross-selling and upselling opportunities within existing accounts", "Provide market feedback to product and marketing teams", "Represent the company at industry conferences and networking events"]},
            {"title": "Procurement Officer", "degree": "Bachelor's in Business Administration, Supply Chain, or related field",
             "skills": ["Procurement processes", "Vendor management", "Contract negotiation", "Cost analysis", "ERP systems", "Compliance"],
             "tools": ["SAP MM", "Oracle Procurement", "Excel", "Contract management systems"],
             "resp_core": ["Manage procurement processes — RFQ, bid evaluation, PO issuance", "Negotiate pricing, terms, and contracts with suppliers", "Evaluate vendor performance and manage supplier relationships", "Ensure procurement compliance with company policies and regulations", "Analyze spending patterns and identify cost reduction opportunities", "Maintain accurate procurement records and contract documentation"],
             "resp_extra": ["Support strategic sourcing initiatives for key categories", "Help develop vendor evaluation criteria and scorecards", "Assist with procurement system improvements and process automation"]},
            {"title": "Business Analyst", "degree": "Bachelor's in Business Administration, IT, or related field",
             "skills": ["Requirements gathering", "Process mapping", "Data analysis", "Stakeholder management", "Documentation", "SQL basics", "Agile/Scrum"],
             "tools": ["Visio", "Jira", "Confluence", "Excel", "Power BI", "Lucidchart"],
             "resp_core": ["Gather and document business requirements through stakeholder interviews and workshops", "Analyze current business processes and identify improvement opportunities", "Create detailed functional specifications for IT development teams", "Facilitate UAT (User Acceptance Testing) and manage defect resolution", "Support project management activities — status reporting, risk tracking", "Bridge communication between business stakeholders and technical teams"],
             "resp_extra": ["Develop process maps and workflow diagrams", "Help prepare business cases for proposed initiatives", "Support data migration planning and validation"]},
            {"title": "Logistics Officer", "degree": "Bachelor's in Supply Chain, Business Administration, or related field",
             "skills": ["Logistics management", "Warehouse operations", "Transportation planning", "Customs procedures", "Excel", "ERP systems"],
             "tools": ["SAP WM/TM", "WMS", "Excel", "GPS tracking systems"],
             "resp_core": ["Manage daily logistics operations — inbound, outbound, and last-mile delivery", "Optimize transportation routes and carrier selection for cost efficiency", "Manage warehouse operations — receiving, storage, picking, dispatch", "Handle customs clearance documentation and coordinate with freight forwarders", "Monitor KPIs — on-time delivery, cost per shipment, inventory accuracy", "Coordinate with sales, procurement, and production on supply planning"],
             "resp_extra": ["Implement logistics process improvements and automation", "Manage returns and reverse logistics processes", "Support import/export compliance with Jordanian customs regulations"]},
            {"title": "Internal Auditor", "degree": "Bachelor's in Accounting or Finance; CIA or ACCA progress preferred",
             "skills": ["Internal auditing standards (IIA)", "Risk assessment", "IFRS", "Data analytics", "Report writing", "Communication", "Analytical skills"],
             "tools": ["ACL/IDEA", "Excel", "SAP", "Audit management software"],
             "resp_core": ["Execute audit engagements — planning, fieldwork, reporting — per the annual audit plan", "Test internal controls and assess their design and operating effectiveness", "Identify control weaknesses and develop practical recommendations", "Prepare audit working papers and clear, concise audit reports", "Follow up on implementation of prior audit recommendations", "Conduct risk-based assessments to prioritize audit coverage"],
             "resp_extra": ["Perform data analytics to identify anomalies and audit focus areas", "Support fraud investigation procedures when required", "Contribute to continuous improvement of audit methodologies"]},
            {"title": "Credit Officer", "degree": "Bachelor's in Finance, Banking, or Economics",
             "skills": ["Credit analysis", "Financial statements analysis", "Risk assessment", "Jordanian banking regulations", "Communication", "Decision-making"],
             "tools": ["Core banking systems", "Excel", "Credit scoring models", "Bloomberg"],
             "resp_core": ["Evaluate credit applications and assess borrower creditworthiness", "Analyze financial statements, cash flows, and collateral values", "Prepare credit proposals with recommendations for approval committees", "Monitor loan portfolio quality and identify early warning signals", "Ensure compliance with CBJ credit regulations and internal lending policies", "Manage relationships with borrowers throughout the credit lifecycle"],
             "resp_extra": ["Participate in credit committee meetings and present analysis", "Help develop and refine credit scoring models", "Support portfolio stress testing and concentration risk analysis"]},
            {"title": "Compliance Officer", "degree": "Bachelor's in Law, Finance, or Business Administration",
             "skills": ["Regulatory compliance", "AML/CFT", "Risk management", "Policy development", "Investigation skills", "Communication"],
             "tools": ["Compliance monitoring systems", "SWIFT screening", "Case management tools", "Microsoft Office"],
             "resp_core": ["Monitor compliance with CBJ regulations, AML law, and internal policies", "Investigate suspicious transactions and file STRs as required", "Conduct compliance reviews and testing across business units", "Develop and update compliance policies, procedures, and manuals", "Deliver compliance training programs to employees", "Support regulatory examination preparation and manage findings remediation"],
             "resp_extra": ["Monitor sanctions lists and ensure screening effectiveness", "Assess compliance risks for new products and services", "Stay current on regulatory developments and advise business units"]},
            {"title": "Treasury Analyst", "degree": "Bachelor's in Finance, Economics, or Accounting",
             "skills": ["Treasury operations", "Cash management", "FX markets", "Money markets", "Risk management", "Excel (advanced)", "Financial instruments"],
             "tools": ["Treasury management systems", "Bloomberg", "Core banking systems", "Excel"],
             "resp_core": ["Manage daily cash positioning and liquidity forecasting", "Execute FX transactions and money market operations", "Monitor interest rate and currency exposures", "Prepare treasury reports — daily position, P&L, risk metrics", "Ensure compliance with CBJ treasury regulations and limits", "Manage bank relationships and negotiate terms for deposits and facilities"],
             "resp_extra": ["Support hedging strategy development and execution", "Help evaluate counterparty credit risk", "Assist with Asset-Liability Management (ALM) reporting"]},
            {"title": "Trade Finance Officer", "degree": "Bachelor's in Finance, Banking, or International Trade",
             "skills": ["Letters of Credit (UCP 600)", "Bank Guarantees", "Documentary collections", "Trade compliance", "Customer service", "Attention to detail"],
             "tools": ["SWIFT", "Trade finance platforms", "Core banking systems", "Excel"],
             "resp_core": ["Process Letters of Credit — issuance, advising, confirming, and payment", "Manage Bank Guarantee lifecycle — issuance, amendments, claims", "Review trade documents for compliance with LC terms and UCP 600 rules", "Handle documentary collections and coordinate with correspondent banks", "Ensure AML/sanctions screening on all trade transactions", "Provide trade finance advisory to corporate banking clients"],
             "resp_extra": ["Support supply chain finance and factoring programs", "Help develop trade finance products and process improvements", "Prepare management reports on trade finance volumes and revenue"]},
        ],
        "mid": [
            {"title": "Senior Accountant", "degree": "Bachelor's in Accounting; CPA, ACCA, or JCPA certification preferred",
             "skills": ["IFRS (expert)", "Financial consolidation", "Tax planning", "Team leadership", "Audit management", "Internal controls", "ERP systems (advanced)"],
             "tools": ["SAP", "Oracle", "Hyperion", "Excel (expert)", "Tax software"],
             "resp_core": ["Oversee monthly, quarterly, and annual financial closing processes", "Prepare consolidated financial statements per IFRS for group entities", "Manage tax compliance — corporate income tax, VAT, withholding tax per Jordanian law", "Supervise and mentor junior accounting staff", "Lead internal control assessments and implement improvements", "Coordinate with external auditors and manage the audit process", "Develop and maintain accounting policies and procedures"],
             "resp_extra": ["Lead financial system implementations and upgrades", "Support M&A due diligence from an accounting perspective", "Drive process automation initiatives in the finance function"]},
            {"title": "Senior Financial Analyst", "degree": "Bachelor's or Master's in Finance, Economics, or Accounting; CFA progress preferred",
             "skills": ["Advanced financial modeling", "Valuation (DCF, multiples)", "Strategic planning", "Board reporting", "Team leadership", "Business partnership", "M&A analysis"],
             "tools": ["Excel (expert)", "Bloomberg", "Power BI", "Capital IQ", "Anaplan"],
             "resp_core": ["Lead financial planning and analysis processes — annual budget, quarterly forecasts", "Build and maintain complex financial models for strategic initiatives", "Prepare board-level financial presentations and investor materials", "Conduct deep-dive analysis on business performance and strategic options", "Partner with business unit leaders as their financial advisor", "Mentor junior analysts and establish FP&A best practices"],
             "resp_extra": ["Lead M&A financial due diligence and integration planning", "Develop scenario analysis for strategic decisions — expansion, capex, pricing", "Implement predictive analytics and automated reporting solutions"]},
            {"title": "Marketing Manager", "degree": "Bachelor's or Master's in Marketing, Business, or Communications",
             "skills": ["Marketing strategy", "Brand management", "Digital marketing (expert)", "Team leadership", "Budget management", "Analytics", "Agency management"],
             "tools": ["Google Analytics", "HubSpot", "Salesforce Marketing Cloud", "Power BI", "Figma"],
             "resp_core": ["Develop and execute integrated marketing strategies aligned with business objectives", "Manage and develop a team of marketing specialists", "Own the marketing budget and optimize spend across channels for maximum ROI", "Lead brand strategy, positioning, and messaging", "Manage relationships with external agencies — creative, PR, media", "Report on marketing performance to senior leadership with data-driven insights"],
             "resp_extra": ["Drive digital transformation of marketing operations", "Lead market research and customer insight programs", "Support new market entry and product launch strategies"]},
            {"title": "Senior HR Officer", "degree": "Bachelor's in HR, Business Administration; SHRM or CIPD progress preferred",
             "skills": ["Jordanian Labor Law (expert)", "Organizational development", "Compensation and benefits", "Employee relations", "Change management", "Team leadership", "HR analytics"],
             "tools": ["HRIS (Workday, SAP HCM)", "LinkedIn Recruiter", "Assessment platforms", "Power BI"],
             "resp_core": ["Lead HR operations and ensure compliance with Jordanian Labor Law", "Develop and implement HR policies, procedures, and employee handbook", "Manage compensation and benefits programs — salary surveys, benchmarking, job grading", "Lead talent management initiatives — succession planning, high-potential development", "Handle complex employee relations cases and disciplinary processes", "Mentor HR team members and drive professional development"],
             "resp_extra": ["Lead organizational development and change management initiatives", "Implement HR analytics and workforce planning capabilities", "Support leadership development and executive coaching programs"]},
            {"title": "Senior Business Analyst", "degree": "Bachelor's in Business, IT, or related field; CBAP preferred",
             "skills": ["Business process reengineering", "Requirements engineering", "Stakeholder management (senior)", "Data analysis (advanced)", "Project management", "Change management", "Mentoring"],
             "tools": ["Jira", "Confluence", "Visio", "Power BI", "SQL", "Lucidchart"],
             "resp_core": ["Lead business analysis for complex, multi-stakeholder transformation projects", "Define product vision, roadmap, and feature prioritization with business owners", "Conduct enterprise-level process analysis and redesign", "Mentor junior BAs and establish business analysis standards", "Manage requirements traceability from business need through implementation", "Facilitate workshops, stakeholder presentations, and executive briefings"],
             "resp_extra": ["Lead vendor evaluation and technology selection processes", "Drive adoption of business analysis tools and methodologies", "Support business case development for strategic investments"]},
            {"title": "Operations Manager", "degree": "Bachelor's or Master's in Business, Operations Management, or Industrial Engineering",
             "skills": ["Operations management", "Process optimization", "Lean/Six Sigma", "Team leadership", "Budget management", "KPI management", "Strategic thinking"],
             "tools": ["ERP systems", "Lean tools", "Power BI", "Project management tools", "Visio"],
             "resp_core": ["Manage day-to-day operations across departments ensuring efficiency and quality", "Develop and implement operational strategies aligned with business objectives", "Lead process improvement initiatives using Lean/Six Sigma methodologies", "Manage operational budget and drive cost optimization", "Build, lead, and develop high-performing operations teams", "Establish and monitor KPIs and SLAs across operational functions", "Report on operational performance to senior leadership"],
             "resp_extra": ["Lead digital transformation initiatives in operations", "Manage vendor relationships and negotiate service agreements", "Drive operational risk management and business continuity planning"]},
            {"title": "Senior Procurement Officer", "degree": "Bachelor's in Business, Supply Chain; CIPS certification preferred",
             "skills": ["Strategic sourcing", "Contract management", "Supplier development", "Cost analysis (expert)", "Negotiation", "Team leadership", "Category management"],
             "tools": ["SAP Ariba", "Oracle Procurement Cloud", "Excel", "Contract management systems"],
             "resp_core": ["Lead strategic sourcing initiatives for high-value categories", "Negotiate complex contracts with key suppliers", "Develop and implement procurement strategies aligned with business objectives", "Manage supplier performance programs and drive continuous improvement", "Mentor procurement staff and establish best practices", "Ensure procurement compliance with regulations and company policies"],
             "resp_extra": ["Drive procurement digitization and process automation", "Implement sustainable procurement practices", "Support make-vs-buy and outsourcing decisions"]},
            {"title": "Senior Auditor", "degree": "Bachelor's in Accounting; CIA, CPA, or ACCA certification preferred",
             "skills": ["Audit methodology (expert)", "Risk-based auditing", "Data analytics", "Team leadership", "Report writing", "Stakeholder management", "Fraud detection"],
             "tools": ["ACL/IDEA", "SAP GRC", "Audit management software", "Power BI", "Excel"],
             "resp_core": ["Lead audit engagements from planning through final report issuance", "Develop risk-based audit programs and testing approaches", "Supervise and mentor audit staff during fieldwork", "Present audit findings and recommendations to management and audit committee", "Evaluate risk management and governance processes", "Manage multiple concurrent audit engagements within timeline and budget"],
             "resp_extra": ["Conduct fraud risk assessments and lead investigation procedures", "Drive continuous auditing and monitoring using data analytics", "Contribute to development of the annual risk-based audit plan"]},
            {"title": "Project Manager — Business Operations", "degree": "Bachelor's in Business, IT, or Engineering; PMP certification preferred",
             "skills": ["Project management (PMI)", "Agile/Scrum", "Stakeholder management", "Budget management", "Risk management", "Team leadership", "Change management"],
             "tools": ["MS Project", "Jira", "Confluence", "Smartsheet", "Power BI"],
             "resp_core": ["Manage end-to-end delivery of business transformation and technology projects", "Develop project plans — scope, timeline, budget, resources, risk mitigation", "Lead cross-functional project teams and manage stakeholder expectations", "Track project progress, manage issues and risks, and report to steering committees", "Ensure projects deliver expected business outcomes within approved constraints", "Manage project budgets and report financial performance"],
             "resp_extra": ["Establish project management standards and templates for the organization", "Mentor junior project managers and team leads", "Drive adoption of agile practices in business operations projects"]},
            {"title": "Senior Compliance Officer", "degree": "Bachelor's in Law, Finance; CAMS or ICA certification preferred",
             "skills": ["Regulatory compliance (expert)", "AML/CFT (advanced)", "Risk assessment", "Policy development", "Team leadership", "Regulatory relations", "Investigation"],
             "tools": ["Compliance platforms", "SWIFT screening", "Case management", "Regulatory portals"],
             "resp_core": ["Lead the compliance function and ensure enterprise-wide regulatory adherence", "Manage AML/CFT program — policies, procedures, monitoring, reporting", "Conduct enterprise compliance risk assessments and develop mitigation plans", "Manage relationships with regulators — CBJ, JSC, and other authorities", "Lead compliance investigations and manage regulatory findings remediation", "Develop and deliver compliance training programs across the organization"],
             "resp_extra": ["Evaluate compliance implications of new products, services, and markets", "Drive compliance technology solutions and system enhancements", "Represent the organization in industry compliance forums and working groups"]},
        ],
    },
}

# ====================================================================
# Description templates
# ====================================================================
OPENING_TEMPLATES = [
    "{company} ({ar}) is {desc}. With a strong commitment to excellence and a deep connection to the Jordanian market, our organization has established itself as a trusted leader across the region. Our {dept} department is at the forefront of our strategic operations, and we are now looking for {a_an} {title} to join our growing team in {location}. This is an exciting opportunity to become part of an organization that values innovation, professional development, and meaningful impact.",
    "Join {company} ({ar}), {desc}. For years, we have been committed to delivering outstanding results for our clients, partners, and the communities we serve across Jordan and the wider region. As our {dept} department continues to expand, we are actively seeking {a_an} {title} to be based in {location}. You will be joining a team of dedicated professionals who are passionate about {domain} and driven by a shared sense of purpose.",
    "As {company} ({ar}) continues to grow its operations and footprint in Jordan, we are looking for talented individuals to help shape the future of our organization. The {dept} department plays a key role in our business strategy, and we are currently seeking {a_an} {title} to be based at our {location} office. This is an opportunity to work within a dynamic environment that encourages continuous learning and career progression.",
    "Are you passionate about {domain}? {company} ({ar}), {desc}, is expanding its team and hiring {a_an} {title} for our {location} office. Our {dept} function is integral to everything we do, and joining our team means becoming part of an organization that is shaping the future of our industry in Jordan. We pride ourselves on our inclusive culture, professional development programs, and commitment to employee well-being.",
    "The {dept} team at {company} ({ar}) plays a critical role in our continued success and growth in the Jordanian market. As {desc}, we take pride in our ability to attract and develop top talent from across the Kingdom. We are currently seeking {a_an} {title} to contribute to our operations in {location}. In this role, you will have the opportunity to work on impactful projects alongside experienced professionals who are invested in your success.",
    "{company} ({ar}) — {desc} — is expanding its {dept} function as part of our broader growth strategy in Jordan and the region. We invite qualified candidates to apply for the position of {title}, based in {location}. Our team is known for its collaborative culture, commitment to innovation, and dedication to delivering value to our stakeholders. This is a chance to join an organization where your contributions will be recognized and rewarded.",
    "Our {dept} team at {company} ({ar}) is at the heart of our day-to-day operations and long-term strategic vision. Based in {location}, this {title} role offers a unique opportunity to make a real impact within a company that has deep roots in Jordan and a forward-looking approach to business. We are looking for motivated individuals who share our passion for {domain} and are eager to grow within a supportive professional environment.",
]

SENIORITY_CONTEXT = {
    "entry": [
        "This is an excellent opportunity for fresh graduates and early-career professionals to launch their career in a supportive, learning-oriented environment. At our company, we believe that investing in young Jordanian talent is essential to our future. We provide structured training programs, one-on-one mentorship from senior professionals, and a clear career progression path to help you develop your skills and grow into more senior roles over time. You will receive regular feedback, participate in professional development workshops, and have access to learning resources that will accelerate your growth.",
        "We welcome applications from recent graduates of Jordanian universities who are eager to begin their professional journey. No prior professional experience is strictly required — what matters most is your eagerness to learn, your attention to detail, your commitment to professional growth, and your ability to adapt in a fast-paced work environment. Our onboarding process is designed to bring you up to speed quickly, and you will be paired with an experienced team member who will guide you through your first months. We strongly believe in promoting from within and providing development opportunities at every career stage.",
        "If you are a recent graduate looking to start your career with a reputable organization in Jordan, this role provides the foundation, training, and exposure you need to build a successful and rewarding career path. We understand that transitioning from university to the professional world can be challenging, which is why we have built a comprehensive support system for our entry-level team members. From structured training programs to regular performance reviews, we are committed to helping you succeed and develop the skills that the Jordanian market demands.",
    ],
    "junior": [
        "This role is ideal for professionals with {years} of experience who are ready to take ownership of their work, contribute meaningfully to team objectives, and demonstrate initiative in solving problems. You will be expected to work with increasing independence while still benefiting from the guidance and mentorship of senior colleagues. Our team values proactive problem-solving, continuous learning, and a collaborative approach to delivering results. This is a stage in your career where you can solidify your expertise, build your professional network, and position yourself for future advancement within our organization.",
        "We are looking for candidates with {years} of hands-on experience who can work independently while continuing to develop their expertise in a collaborative team environment. In this role, you will have the opportunity to take on challenging assignments, participate in cross-functional projects, and contribute your ideas to improve processes and outcomes. We believe in empowering our team members with the autonomy to make decisions while providing the support and resources needed to succeed. Your growth trajectory here will be defined by your initiative, your contributions, and your willingness to go beyond the expected.",
        "With {years} of relevant experience, you will bring practical knowledge and demonstrated skills to the role while benefiting from opportunities to expand your capabilities and take on new and exciting challenges. At this level, we expect you to be a reliable contributor who can manage your workload effectively, communicate clearly with stakeholders, and proactively identify opportunities for improvement. Our organization invests in continuous professional development, and you will have access to training programs, industry conferences, and certification support to advance your career.",
    ],
    "mid": [
        "This is a mid-level role for experienced professionals who are ready to take on greater responsibility, lead strategic initiatives, and mentor junior team members. You will have significant ownership of key deliverables and will be expected to drive outcomes that align with our department's goals and the company's broader strategic direction. Your experience and judgment will be valued as you help shape our approach to {domain_placeholder} and contribute to building a high-performing team. We are looking for someone who can balance hands-on execution with strategic thinking and who is committed to developing the next generation of talent within our organization.",
        "We are seeking a seasoned professional with {years} of experience who can drive results, lead complex projects, and contribute to strategic decisions within the department. In this role, you will serve as a key point of contact for internal and external stakeholders, provide expert guidance to your team, and play a central role in departmental planning and execution. Your ability to navigate complex challenges, communicate effectively at all levels, and maintain high standards of quality will be essential to your success and to the continued growth of our team.",
        "In this role, you will leverage your {years} of experience to own critical processes, guide junior staff through coaching and mentorship, and partner with senior leadership on departmental strategy and organizational development. We are looking for a professional who combines deep subject matter expertise with strong interpersonal skills and a genuine commitment to team success. You will be expected to lead by example, foster a positive team culture, and contribute to initiatives that strengthen our competitive position in the Jordanian market.",
    ],
}

CLOSING_TEMPLATES = [
    "\n\nWhat We Offer:\n- Competitive salary in JOD commensurate with experience and qualifications\n- Comprehensive health insurance coverage for you and your dependents\n- Annual leave entitlement in accordance with Jordanian Labor Law\n- Professional development budget for training, certifications, and conferences\n- Transportation allowance or company shuttle service\n- Opportunities for career advancement and internal mobility\n- A supportive and inclusive work environment that values diversity\n\n{company} is an equal opportunity employer. We are committed to creating a diverse and inclusive workplace where every team member can thrive. Our hiring process is based on merit, qualifications, and the potential to contribute to our mission. If you meet the qualifications outlined above and are ready to take the next step in your career, we strongly encourage you to apply.\n\nApplications should be submitted through our careers portal. Please include your updated CV and a brief cover letter highlighting your relevant experience and motivation for joining our team. Only shortlisted candidates will be contacted for an interview. We appreciate your interest in joining {company}.",
    "\n\nWhat We Offer:\n- Competitive compensation package in JOD based on experience\n- Medical and dental insurance for you and your family\n- Annual leave and public holidays per Jordanian Labor Law\n- End-of-service gratuity as per Jordanian regulations\n- Training and professional development opportunities including certification support\n- Performance-based bonuses and recognition programs\n- A collaborative work culture that encourages growth and innovation\n\n{company} invests in its people — we support professional certifications, sponsor relevant training programs, and provide a clear pathway for career advancement. Our team members are our greatest asset, and we are committed to creating an environment where you can do your best work and achieve your professional goals.\n\nTo apply, please submit your CV and a cover letter in English or Arabic through our online application portal. We look forward to hearing from qualified candidates who share our values and are excited about contributing to our continued success in Jordan.",
    "\n\nWhat We Offer:\n- Attractive salary in JOD with annual performance reviews\n- Comprehensive medical insurance coverage\n- Paid annual leave and sick leave per Jordanian regulations\n- Professional development opportunities and training programs\n- Transportation allowance and meal subsidy\n- Dynamic and supportive work environment\n- Opportunities for cross-departmental collaboration and growth\n\nAt {company}, we value our employees and recognize that their dedication and talent are the foundation of our success. We are committed to developing local Jordanian talent and providing our team members with the resources, support, and opportunities they need to excel in their roles and advance in their careers.\n\nInterested candidates should submit their applications through our online careers portal. Please include an updated CV and a cover letter explaining your interest in this position and how your qualifications align with the requirements. We will review all applications carefully and reach out to shortlisted candidates to schedule interviews. We look forward to reviewing your profile and potentially welcoming you to our team.",
]

DEPARTMENTS = {
    "tech": ["Engineering", "Technology", "IT", "Digital Products", "Software Development", "Innovation", "Data & Analytics", "Infrastructure", "Information Security", "DevOps & Platform"],
    "business_finance": ["Finance", "Accounting", "Human Resources", "Marketing", "Sales", "Operations", "Procurement", "Compliance", "Risk Management", "Corporate Banking", "Treasury", "Internal Audit", "Business Development"],
}

DOMAINS = {
    "tech": ["technology and innovation", "software development", "data and analytics", "IT infrastructure", "cybersecurity", "digital transformation", "mobile technology", "cloud computing"],
    "business_finance": ["finance and banking", "business operations", "accounting and audit", "marketing and sales", "human resources", "procurement and supply chain", "risk management", "compliance and governance"],
}


def a_an(title: str) -> str:
    """Return 'a' or 'an' based on the title."""
    return "an" if title[0].lower() in "aeiou" else "a"


ABOUT_COMPANY_TEMPLATES = [
    "About {company}:\n{company} ({ar}) has built a strong reputation in the {industry} sector through years of dedication to quality, innovation, and customer satisfaction. Our headquarters are located in {location}, and we have expanded our operations to serve clients and stakeholders across Jordan and the wider MENA region. We believe that our people are our most important asset, and we are committed to attracting, developing, and retaining top talent from across the Kingdom. Our workplace culture emphasizes collaboration, transparency, and continuous improvement, and we take pride in providing an environment where every team member has the opportunity to grow and succeed.",
    "About {company}:\nEstablished as a key player in the {industry} space, {company} ({ar}) has consistently delivered excellence and innovation from our base in {location}. We serve a diverse portfolio of clients and partners, and our success is driven by the talented individuals who make up our team. At {company}, we foster a culture of ownership and accountability, where every employee is empowered to contribute ideas, take initiative, and shape the direction of our business. We are proud to be a significant employer in Jordan and to contribute to the economic development of the Kingdom through our operations and community engagement programs.",
    "About {company}:\n{company} ({ar}) is a respected organization in the {industry} field, known for its commitment to excellence, integrity, and innovation. Operating primarily from {location}, we have built lasting relationships with our clients, partners, and the communities we serve. Our team is composed of talented professionals who bring diverse perspectives and expertise to their work every day. We invest significantly in employee development, offer competitive compensation packages, and maintain a workplace culture that values both individual achievement and team success. As we continue to grow, we are looking for individuals who share our vision and want to be part of our journey forward.",
]

DEPT_CONTEXT_TEMPLATES = [
    "About the {dept} Department:\nThe {dept} department at {company} is a cornerstone of our organizational structure and plays a vital role in driving our business objectives forward. Our team of dedicated professionals works collaboratively to ensure that {company} maintains its competitive edge and delivers exceptional results for our stakeholders. The department operates with a focus on innovation, efficiency, and quality, and we are always looking for ways to improve our processes and capabilities. As a member of this team, you will have the opportunity to work alongside experienced colleagues, contribute to meaningful projects, and develop your skills in a supportive and challenging environment.",
    "About the {dept} Team:\nOur {dept} team is one of the most dynamic and impactful groups within {company}. We are responsible for a wide range of critical functions that directly contribute to the company's success and growth in the Jordanian market. The team operates with a strong sense of purpose and collaboration, and we take pride in our ability to deliver results that exceed expectations. We value diverse perspectives, encourage open communication, and invest in the professional development of every team member. Joining our {dept} team means becoming part of a group that is committed to excellence and making a positive impact.",
    "About the {dept} Function:\nThe {dept} function at {company} serves as a strategic pillar supporting the organization's operations and growth initiatives. Our team combines deep expertise with a forward-thinking approach to ensure that we remain at the forefront of our industry. We work closely with other departments across the organization to align our efforts with the company's overall strategy and to deliver integrated solutions that create value for all stakeholders. As part of this team, you will have the chance to contribute to high-visibility projects, collaborate with talented colleagues, and advance your career within a leading Jordanian organization.",
]

DAY_IN_LIFE_TEMPLATES = [
    "What a Typical Day Looks Like:\nIn this role, your day-to-day will be varied and engaging. You might start the morning by reviewing priorities with your team lead, followed by focused work on your current projects and deliverables. Collaboration is a key part of our work culture — you will regularly participate in team meetings, brainstorming sessions, and cross-functional discussions. Afternoons may involve working on documentation, conducting research, or meeting with internal stakeholders to align on requirements and timelines. We value work-life balance and ensure that our team members have the flexibility and support they need to perform at their best every day.",
    "Day-to-Day in This Role:\nYour typical workday will involve a mix of independent work and collaborative activities. You will begin each day by reviewing your task list and priorities, then spend focused time executing on your key responsibilities. Throughout the day, you will interact with colleagues across the department and other teams, participate in regular check-ins and status meetings, and contribute to problem-solving discussions. We encourage our team members to ask questions, share ideas, and take ownership of their work. No two days are exactly alike, and the variety of tasks and challenges will keep you engaged and constantly learning.",
]

GROWTH_TEMPLATES = [
    "Growth and Development:\n{company} is deeply committed to the professional growth of its employees. In this role, you will have access to a range of development opportunities, including on-the-job training, mentorship from experienced professionals, access to online learning platforms, and sponsorship for relevant certifications and courses. We conduct regular performance reviews and career planning discussions to ensure that every team member has a clear path for advancement. Many of our current leaders started in positions similar to this one, and we take pride in our track record of promoting from within.",
    "Your Career Path:\nWe believe in nurturing talent and providing clear growth trajectories for our team members. As {a_an} {title}, you will have the opportunity to develop new skills, take on increasing responsibility, and progress within the organization. {company} offers structured career development programs, regular feedback and coaching, access to professional training, and opportunities to participate in high-impact projects that will accelerate your growth. We encourage you to take ownership of your development journey, and we will provide the support and resources you need to succeed.",
]

def build_description(role: dict, company: dict, seniority: str, location: str, years_exp: str) -> str:
    """Build a realistic job description from templates. Targets 800-1500 words."""
    sector = "tech" if any(k in company["ind"].lower() for k in ["tech", "software", "tele", "it", "gaming", "ai"]) else "business_finance"

    dept = random.choice(DEPARTMENTS.get(sector, DEPARTMENTS["business_finance"]))
    domain = random.choice(DOMAINS.get(sector, DOMAINS["business_finance"]))

    # Opening paragraph (expanded)
    opening = random.choice(OPENING_TEMPLATES).format(
        company=company["name"], ar=company["ar"], desc=company["desc"],
        dept=dept, title=role["title"], location=location,
        a_an=a_an(role["title"]), domain=domain,
    )

    # About the company paragraph
    about_company = random.choice(ABOUT_COMPANY_TEMPLATES).format(
        company=company["name"], ar=company["ar"], industry=company["ind"], location=location,
    )

    # About the department paragraph
    dept_context = random.choice(DEPT_CONTEXT_TEMPLATES).format(
        dept=dept, company=company["name"],
    )

    # Seniority context paragraph (expanded)
    seniority_para = random.choice(SENIORITY_CONTEXT[seniority]).format(
        years=years_exp, domain_placeholder=domain,
    )

    # Role summary paragraph
    summary_options = [
        f"As {a_an(role['title'])} {role['title']}, you will be responsible for contributing to the {dept.lower()} function, working closely with cross-functional teams to deliver high-quality outcomes that support {company['name']}'s strategic objectives. This position reports to the {dept} Manager and offers exposure to a wide range of {domain} activities. You will be expected to bring a proactive attitude, strong work ethic, and a genuine desire to learn and contribute from day one.",
        f"The {role['title']} will play an important role in supporting the {dept.lower()} team's objectives and contributing to the department's overall success. You will work on meaningful projects that have a direct impact on our business, gain exposure to industry best practices and methodologies, and have the opportunity to develop both technically and professionally. This role offers a balanced mix of independent work and collaborative engagement with colleagues across the organization.",
        f"In this role, you will support the {dept.lower()} team's daily operations and strategic initiatives, ensuring that deliverables meet the highest standards of quality and timeliness. You will gain hands-on experience in {domain}, collaborate with talented colleagues from diverse backgrounds, and contribute to {company['name']}'s continued success and growth in the Jordanian market. We are looking for someone who is motivated, detail-oriented, and eager to make a positive contribution to our team.",
    ]
    summary = random.choice(summary_options)

    # Responsibilities section (expanded with details)
    all_resp = role["resp_core"] + role.get("resp_extra", [])
    random.shuffle(all_resp)
    num_resp = min(len(all_resp), random.randint(11, 14))
    resp_items = all_resp[:num_resp]

    # Add additional generic responsibilities to ensure breadth
    generic_resp = [
        f"Contribute to the continuous improvement of {dept.lower()} processes, workflows, and operational efficiency across the team",
        f"Prepare regular reports and documentation as required by management and internal stakeholders",
        f"Participate in departmental meetings, brainstorming sessions, and planning activities to align on priorities and goals",
        f"Stay updated on industry trends, emerging technologies, and best practices relevant to {domain}",
        f"Support the onboarding and training of new team members as the department continues to grow",
        f"Adhere to company policies, procedures, and quality standards in all aspects of your work",
        f"Communicate effectively with team members, managers, and cross-functional stakeholders to ensure alignment on objectives and deliverables",
    ]
    random.shuffle(generic_resp)
    # Add 2-3 generic responsibilities that aren't duplicates
    for gr in generic_resp[:3]:
        if not any(gr[:30].lower() in r.lower() for r in resp_items):
            resp_items.append(gr)

    resp_section = "Key Responsibilities:\n" + "\n".join(f"- {r}" for r in resp_items)

    # Requirements section (expanded)
    skills = role["skills"][:]
    random.shuffle(skills)
    unis = random.sample(UNIVERSITIES, min(3, len(UNIVERSITIES)))
    uni_str = ", ".join(unis)

    req_items = [
        f"{role['degree']} from a recognized and accredited university. Graduates of leading Jordanian universities such as {uni_str} are especially encouraged to apply.",
    ]
    if seniority == "entry":
        req_items.append(f"{years_exp} years of relevant experience. Fresh graduates with strong academic records, relevant coursework, and a demonstrated passion for {domain} are welcome and encouraged to apply.")
    else:
        req_items.append(f"A minimum of {years_exp} years of relevant professional experience in a similar role or industry. Candidates with experience in the Jordanian market will be given preference.")

    # Add skills as requirements with more detail
    skill_chunks = [skills[i:i+2] for i in range(0, len(skills), 2)]
    for chunk in skill_chunks[:5]:
        if len(chunk) == 2:
            req_items.append(f"Proficiency in {chunk[0]} and {chunk[1]}, with the ability to apply these skills in a professional setting to deliver tangible results.")
        else:
            req_items.append(f"Solid working knowledge of {chunk[0]} and the ability to apply it effectively in day-to-day tasks and projects.")

    req_items.extend([
        "Strong communication skills in both Arabic and English (written and spoken). The ability to draft clear documentation, present ideas to stakeholders, and participate actively in meetings is essential.",
        "Excellent analytical and problem-solving abilities with keen attention to detail. You should be comfortable analyzing data, identifying patterns, and making data-informed recommendations.",
        f"Ability to work effectively in a team environment, collaborate across departments, and build positive working relationships with colleagues at all levels of the organization.",
        "Strong organizational and time management skills with the ability to prioritize tasks, meet deadlines, and manage multiple responsibilities simultaneously.",
    ])

    if seniority == "mid":
        req_items.append("Demonstrated ability to mentor junior team members, lead projects from initiation to completion, and contribute to strategic planning and decision-making at the departmental level.")

    if seniority in ("junior", "mid"):
        req_items.append(f"Proven track record of delivering quality work in a professional environment, with strong references from previous employers or clients.")

    # Add tools
    if role.get("tools"):
        tools_str = ", ".join(role["tools"][:4])
        req_items.append(f"Hands-on experience with relevant tools and systems such as {tools_str}. Familiarity with additional industry-standard tools is a plus.")

    req_section = "Requirements and Qualifications:\n" + "\n".join(f"- {r}" for r in req_items)

    # Nice-to-have section (expanded)
    nice_items = []
    if role.get("tools") and len(role["tools"]) > 4:
        nice_items.append(f"Experience with additional tools such as {', '.join(role['tools'][4:])}, or similar platforms and technologies.")
    nice_items.extend([
        "Professional certifications relevant to the role (e.g., industry-recognized credentials, specialized training programs, or vendor-specific certifications).",
        "Previous experience working in a similar industry, organizational context, or with comparable products and services.",
        f"Knowledge of the Jordanian market, local business practices, and regulatory environment as it pertains to {domain}.",
    ])
    if sector == "business_finance":
        nice_items.append("Knowledge of Central Bank of Jordan (CBJ) regulations, International Financial Reporting Standards (IFRS), and local compliance requirements.")
    if seniority in ("entry", "junior"):
        nice_items.append("Participation in university projects, internships, hackathons, or extracurricular activities that demonstrate initiative, leadership, and a passion for your field.")
    if seniority == "mid":
        nice_items.append("Experience managing cross-functional projects, leading small teams, or driving organizational change initiatives.")
    nice_items.append("A genuine passion for continuous learning and professional self-improvement, with a proactive attitude toward staying current with industry developments.")

    random.shuffle(nice_items)
    nice_section = "Nice-to-Have / Preferred Qualifications:\n" + "\n".join(f"- {n}" for n in nice_items[:5])

    # Day in life section (randomly include for more word count)
    day_in_life = random.choice(DAY_IN_LIFE_TEMPLATES)

    # Growth section
    growth = random.choice(GROWTH_TEMPLATES).format(
        company=company["name"], title=role["title"], a_an=a_an(role["title"]),
    )

    # Closing
    closing = random.choice(CLOSING_TEMPLATES).format(company=company["name"])

    # Assemble full description
    description = f"{opening}\n\n{about_company}\n\n{dept_context}\n\n{seniority_para}\n\n{summary}\n\n{resp_section}\n\n{req_section}\n\n{nice_section}\n\n{day_in_life}\n\n{growth}{closing}"

    return description


def main():
    with open(GAP_SPEC, encoding="utf-8") as f:
        gap_spec = json.load(f)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    now = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")

    priority_order = [
        ("business_finance", "entry"),
        ("tech", "entry"),
        ("tech", "junior"),
        ("business_finance", "junior"),
        ("business_finance", "mid"),
        ("tech", "mid"),
    ]

    generated = 0
    skipped = 0

    for sector, seniority in priority_order:
        gap = next((g for g in gap_spec["gaps"]
                     if g["sector"] == sector and g["seniority_level"] == seniority), None)
        if not gap or gap["count"] <= 0:
            continue

        roles = ROLES[sector][seniority]
        companies = COMPANIES[sector]

        print(f"\n--- {sector}/{seniority}: {gap['count']} postings ---")

        for i in range(gap["count"]):
            post_id = f"synthetic_{sector}_{seniority}_{i+1:03d}"
            fp = OUTPUT_DIR / f"{post_id}.json"

            if fp.exists():
                skipped += 1
                continue

            role = roles[i % len(roles)]
            company = companies[i % len(companies)]
            location = random.choice(LOCATIONS)
            career_level = CAREER_LEVEL_STRINGS[seniority]
            years_exp = random.choice(YEARS_EXP[seniority])

            # Random date [today - 30, today]
            today = datetime(2026, 5, 8)
            date_posted = (today - timedelta(days=random.randint(0, 30))).strftime("%Y-%m-%d")

            description = build_description(role, company, seniority, location, years_exp)
            word_count = len(description.split())

            posting = {
                "id": post_id,
                "source": "synthetic",
                "url": "",
                "title": role["title"],
                "company": company["name"],
                "location": location,
                "date_posted": date_posted,
                "ref_number": "",
                "career_level": career_level,
                "years_experience": years_exp,
                "degree": role["degree"],
                "industry": company["ind"],
                "description": description,
                "scraped_at": now,
                "sector": sector,
                "seniority_level": seniority,
                "role_family": role["title"].lower().replace(" ", "_")[:30],
                "confidence": 1.0,
            }

            with open(fp, "w", encoding="utf-8") as f:
                json.dump(posting, f, ensure_ascii=False, indent=2)

            generated += 1
            print(f"  [{generated:3d}] {post_id:45s} {role['title'][:35]:35s} @ {company['name'][:20]:20s} ({word_count}w)")

    # Summary
    total_files = len(list(OUTPUT_DIR.glob("*.json")))
    print(f"\n{'='*60}")
    print(f"GENERATION COMPLETE")
    print(f"{'='*60}")
    print(f"  Generated this run: {generated}")
    print(f"  Skipped (existing): {skipped}")
    print(f"  Total files:        {total_files}")

    # Word count stats
    word_counts = []
    for fp in OUTPUT_DIR.glob("*.json"):
        with open(fp, encoding="utf-8") as f:
            j = json.load(f)
        word_counts.append(len(j.get("description", "").split()))
    if word_counts:
        under_800 = [w for w in word_counts if w < 800]
        print(f"\n  Word counts: min={min(word_counts)}, max={max(word_counts)}, avg={sum(word_counts)//len(word_counts)}")
        if under_800:
            print(f"  WARNING: {len(under_800)} postings under 800 words (min: {min(under_800)})")
        else:
            print(f"  All postings >= 800 words")


if __name__ == "__main__":
    main()
