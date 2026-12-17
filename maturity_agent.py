#!/usr/bin/env python3
"""
IT Maturity Gap Analyzer Agent
===============================
Evaluates an enterprise's IT maturity level, finds global companies that were
at a similar stage, and identifies proven solutions you can implement & sell.

Built for the Cameroonian/African market — but works for any emerging-market enterprise.

Usage:
    python3 maturity_agent.py                # Interactive mode
    python3 maturity_agent.py --batch FILE   # Batch mode from JSON file
"""

import os
import sys
import json
import textwrap
from datetime import datetime

try:
    import anthropic
    HAS_ANTHROPIC = True
except ImportError:
    HAS_ANTHROPIC = False

try:
    from rich.console import Console
    from rich.table import Table
    from rich.panel import Panel
    from rich.markdown import Markdown
    from rich.progress import Progress, SpinnerColumn, TextColumn
    from rich.prompt import Prompt, IntPrompt, Confirm
    from rich import box
    HAS_RICH = True
except ImportError:
    HAS_RICH = False


# ─── Configuration ───────────────────────────────────────────────────────────

MATURITY_LEVELS = {
    1: {
        "name": "Initial / Ad-hoc",
        "description": "No formal IT processes. Manual work dominates. Technology used sporadically.",
        "color": "red",
        "global_era": "Pre-2000s in developed markets",
    },
    2: {
        "name": "Emerging / Reactive",
        "description": "Basic IT infrastructure exists. Some email/internet. IT is a cost center, not strategic.",
        "color": "orange1",
        "global_era": "Early 2000s in developed markets",
    },
    3: {
        "name": "Defined / Standardized",
        "description": "Standard software (ERP/CRM basics). Some processes digitized. IT policies exist.",
        "color": "yellow",
        "global_era": "2005-2010 in developed markets",
    },
    4: {
        "name": "Managed / Integrated",
        "description": "Data-driven decisions. Integrated systems. Cloud adoption. Digital channels active.",
        "color": "green",
        "global_era": "2010-2018 in developed markets",
    },
    5: {
        "name": "Optimizing / Innovative",
        "description": "AI/ML in operations. Full digital transformation. Innovation culture. Tech as competitive advantage.",
        "color": "blue",
        "global_era": "2018-present in developed markets",
    },
}

ASSESSMENT_DIMENSIONS = [
    {
        "id": "infrastructure",
        "name": "IT Infrastructure",
        "icon": "🖥️",
        "questions": [
            {
                "text": "How does the company handle its servers and hosting?",
                "options": {
                    1: "No servers. Everything on paper or personal computers.",
                    2: "One local server or shared hosting. No redundancy.",
                    3: "Dedicated servers, basic network. Some cloud services.",
                    4: "Hybrid cloud. Virtualization. Monitored infrastructure.",
                    5: "Full cloud-native or advanced hybrid. Auto-scaling. IaC.",
                },
            },
            {
                "text": "What is the state of the company's network and connectivity?",
                "options": {
                    1: "No network. Staff use personal data/WiFi if anything.",
                    2: "Basic WiFi/LAN. Frequent outages. No VPN.",
                    3: "Stable LAN/WiFi. Internet backup line. Basic firewall.",
                    4: "Redundant connections. VPN for remote work. SD-WAN.",
                    5: "Enterprise-grade network. Full redundancy. Zero-trust.",
                },
            },
        ],
    },
    {
        "id": "software",
        "name": "Software & Applications",
        "icon": "📱",
        "questions": [
            {
                "text": "What business software does the company use?",
                "options": {
                    1: "Microsoft Office / paper only. No business software.",
                    2: "Basic accounting software. Maybe pirated licenses.",
                    3: "Licensed ERP or CRM (Sage, Odoo, etc.). Some custom apps.",
                    4: "Integrated ERP/CRM. Custom web/mobile apps. API integrations.",
                    5: "Full SaaS stack. Microservices. CI/CD. Modern dev practices.",
                },
            },
            {
                "text": "How are internal processes handled?",
                "options": {
                    1: "All manual — paper forms, phone calls, physical signatures.",
                    2: "Some Excel/Google Sheets tracking. Email-based approvals.",
                    3: "Workflow tools for some processes. Digital signatures exist.",
                    4: "Most processes digitized. BPM tools. Automated approvals.",
                    5: "Full process automation. RPA. AI-assisted workflows.",
                },
            },
        ],
    },
    {
        "id": "data",
        "name": "Data Management & Analytics",
        "icon": "📊",
        "questions": [
            {
                "text": "How does the company store and manage its data?",
                "options": {
                    1: "Paper files. USB drives. No organized digital storage.",
                    2: "Shared folders on a PC or basic NAS. No backups.",
                    3: "Database (MySQL/PostgreSQL). Regular backups. Some structure.",
                    4: "Data warehouse. Automated ETL. Data governance policies.",
                    5: "Data lake/lakehouse. Real-time streaming. ML pipelines.",
                },
            },
            {
                "text": "How are business decisions informed by data?",
                "options": {
                    1: "Gut feeling. No reporting. Owner decides everything.",
                    2: "Monthly Excel reports. Basic financial statements.",
                    3: "Dashboards (Power BI/Tableau). KPIs tracked. Some analytics.",
                    4: "Advanced analytics. Predictive models. A/B testing.",
                    5: "AI-driven insights. Real-time dashboards. Prescriptive analytics.",
                },
            },
        ],
    },
    {
        "id": "security",
        "name": "Cybersecurity",
        "icon": "🔒",
        "questions": [
            {
                "text": "What cybersecurity measures are in place?",
                "options": {
                    1: "None. Default passwords. No antivirus.",
                    2: "Basic antivirus. Passwords exist but weak/shared.",
                    3: "Firewall. Antivirus. Password policies. Some access control.",
                    4: "SIEM. MFA. Regular audits. Incident response plan. Encryption.",
                    5: "SOC/MSSP. Zero-trust. Pen testing. ISO 27001 or equivalent.",
                },
            },
        ],
    },
    {
        "id": "people",
        "name": "Digital Skills & Culture",
        "icon": "👥",
        "questions": [
            {
                "text": "What is the IT team situation?",
                "options": {
                    1: "No IT staff. The 'tech-savvy' employee handles everything.",
                    2: "1-2 IT support staff. Break/fix mentality.",
                    3: "Small IT team. Some developers. Training budget exists.",
                    4: "Dedicated IT department. Dev team. CTO/CIO role filled.",
                    5: "Engineering culture. Tech leadership at board level. R&D team.",
                },
            },
            {
                "text": "How digitally literate is the general staff?",
                "options": {
                    1: "Most staff can barely use a computer.",
                    2: "Staff can use Office/email. Resistant to new tools.",
                    3: "Staff comfortable with business software. Some champions.",
                    4: "Staff trained regularly. Digital-first mindset. Low resistance.",
                    5: "Everyone tech-fluent. Innovation encouraged. Internal hackathons.",
                },
            },
        ],
    },
    {
        "id": "customer",
        "name": "Customer-Facing Technology",
        "icon": "🌐",
        "questions": [
            {
                "text": "How does the company interact with customers digitally?",
                "options": {
                    1: "No digital presence. Walk-in or phone only.",
                    2: "Facebook page or basic website. WhatsApp for orders.",
                    3: "Professional website. Online catalog. Social media active.",
                    4: "E-commerce. Mobile app. CRM-driven marketing. Chatbot.",
                    5: "Omnichannel. Personalization. AI recommendations. Self-service portal.",
                },
            },
            {
                "text": "How are payments and transactions handled?",
                "options": {
                    1: "Cash only.",
                    2: "Cash + mobile money (MTN MoMo, Orange Money).",
                    3: "Mobile money + bank transfers. Basic POS system.",
                    4: "Integrated payment gateway. Multiple options. Automated invoicing.",
                    5: "Full payment orchestration. Subscription billing. Multi-currency.",
                },
            },
        ],
    },
    {
        "id": "governance",
        "name": "IT Governance & Strategy",
        "icon": "📋",
        "questions": [
            {
                "text": "Is there an IT strategy or digital roadmap?",
                "options": {
                    1: "No. IT is an afterthought.",
                    2: "Owner has vague plans. No written strategy.",
                    3: "Written IT plan. Annual budget. Some alignment with business goals.",
                    4: "Digital transformation roadmap. KPIs for IT. Board oversight.",
                    5: "IT and business fully aligned. Innovation pipeline. Tech M&A.",
                },
            },
        ],
    },
]

# ─── Utility: Console Abstraction ────────────────────────────────────────────

class SimpleConsole:
    """Fallback console when Rich is not available."""

    def print(self, text="", **kwargs):
        if hasattr(text, '__str__'):
            print(str(text))
        else:
            print(text)

    def rule(self, title="", **kwargs):
        print(f"\n{'=' * 60}")
        if title:
            print(f"  {title}")
            print('=' * 60)


def get_console():
    if HAS_RICH:
        return Console()
    return SimpleConsole()


# ─── Core: Assessment Engine ─────────────────────────────────────────────────

class AssessmentEngine:
    """Runs the IT maturity questionnaire and computes scores."""

    def __init__(self, console):
        self.console = console
        self.scores = {}
        self.enterprise_info = {}

    def collect_enterprise_info(self):
        """Gather basic info about the enterprise being assessed."""
        self.console.print()
        if HAS_RICH:
            self.console.print(Panel(
                "[bold]Let's start by understanding the enterprise.[/bold]\n"
                "Answer a few questions about the company you want to assess.",
                title="📋 Enterprise Profile",
                border_style="cyan",
            ))

            self.enterprise_info = {
                "name": Prompt.ask("\n  Company name"),
                "sector": Prompt.ask("  Industry/Sector (e.g., Agriculture, Banking, Retail, Logistics, Healthcare)"),
                "size": Prompt.ask("  Company size", choices=["micro", "small", "medium", "large"], default="small"),
                "employees": Prompt.ask("  Approximate number of employees"),
                "location": Prompt.ask("  City/Region", default="Cameroon"),
                "annual_revenue": Prompt.ask("  Approximate annual revenue range",
                                             choices=["<50M FCFA", "50-500M FCFA", "500M-5B FCFA", ">5B FCFA"],
                                             default="50-500M FCFA"),
                "years_in_business": Prompt.ask("  Years in business"),
                "current_pain": Prompt.ask("  What is the biggest IT/digital pain point right now?"),
            }
        else:
            print("\n📋 Enterprise Profile")
            print("-" * 40)
            self.enterprise_info = {
                "name": input("  Company name: "),
                "sector": input("  Industry/Sector: "),
                "size": input("  Company size (micro/small/medium/large): "),
                "employees": input("  Approximate number of employees: "),
                "location": input("  City/Region [Cameroon]: ") or "Cameroon",
                "annual_revenue": input("  Revenue range (<50M / 50-500M / 500M-5B / >5B FCFA): "),
                "years_in_business": input("  Years in business: "),
                "current_pain": input("  Biggest IT/digital pain point: "),
            }

        return self.enterprise_info

    def run_assessment(self):
        """Run the full assessment questionnaire."""
        self.console.print()
        if HAS_RICH:
            self.console.print(Panel(
                "[bold]IT Maturity Assessment[/bold]\n"
                "For each question, rate the company from 1 (lowest) to 5 (highest).\n"
                "Read the descriptions carefully and pick the one that best matches.",
                title="📝 Assessment",
                border_style="yellow",
            ))

        total_score = 0
        total_questions = 0

        for dim in ASSESSMENT_DIMENSIONS:
            self.console.print()
            if HAS_RICH:
                self.console.rule(f"{dim['icon']}  {dim['name']}")
            else:
                print(f"\n{'=' * 50}")
                print(f"  {dim['icon']}  {dim['name']}")
                print('=' * 50)

            dim_score = 0
            dim_questions = 0

            for q in dim["questions"]:
                self.console.print(f"\n  [bold]{q['text']}[/bold]" if HAS_RICH else f"\n  {q['text']}")
                for level, desc in q["options"].items():
                    if HAS_RICH:
                        color = MATURITY_LEVELS[level]["color"]
                        self.console.print(f"    [{color}]{level}[/{color}] — {desc}")
                    else:
                        print(f"    {level} — {desc}")

                while True:
                    try:
                        if HAS_RICH:
                            answer = IntPrompt.ask("\n  Your rating", default=2)
                        else:
                            raw = input("\n  Your rating (1-5) [2]: ").strip()
                            answer = int(raw) if raw else 2

                        if 1 <= answer <= 5:
                            dim_score += answer
                            dim_questions += 1
                            break
                        else:
                            print("  Please enter a number between 1 and 5.")
                    except (ValueError, KeyboardInterrupt):
                        print("  Please enter a number between 1 and 5.")

            avg = dim_score / dim_questions if dim_questions > 0 else 0
            self.scores[dim["id"]] = {
                "name": dim["name"],
                "icon": dim["icon"],
                "score": round(avg, 1),
                "raw_total": dim_score,
                "question_count": dim_questions,
            }
            total_score += dim_score
            total_questions += dim_questions

        overall = round(total_score / total_questions, 1) if total_questions > 0 else 0
        self.scores["_overall"] = {
            "score": overall,
            "level": max(1, min(5, round(overall))),
            "total_questions": total_questions,
        }

        return self.scores

    def get_maturity_level(self):
        return self.scores.get("_overall", {}).get("level", 1)

    def get_overall_score(self):
        return self.scores.get("_overall", {}).get("score", 1.0)

    def display_results(self):
        """Show the assessment results in a formatted table."""
        overall = self.scores["_overall"]
        level_info = MATURITY_LEVELS[overall["level"]]

        self.console.print()
        if HAS_RICH:
            self.console.print(Panel(
                f"[bold]Overall Maturity Score: {overall['score']}/5.0[/bold]\n"
                f"Level: [{level_info['color']}]{overall['level']} — {level_info['name']}[/{level_info['color']}]\n"
                f"\n{level_info['description']}\n"
                f"\nGlobal equivalent: {level_info['global_era']}",
                title="📊 Assessment Results",
                border_style="green",
            ))

            table = Table(title="Dimension Breakdown", box=box.ROUNDED)
            table.add_column("Dimension", style="cyan", no_wrap=True)
            table.add_column("Score", justify="center")
            table.add_column("Level", justify="center")
            table.add_column("Status", justify="center")

            for dim_id, dim_data in self.scores.items():
                if dim_id.startswith("_"):
                    continue
                score = dim_data["score"]
                level = max(1, min(5, round(score)))
                bar = "█" * level + "░" * (5 - level)
                level_name = MATURITY_LEVELS[level]["name"].split("/")[0].strip()
                color = MATURITY_LEVELS[level]["color"]
                table.add_row(
                    f"{dim_data['icon']} {dim_data['name']}",
                    f"[{color}]{score}[/{color}]",
                    f"[{color}]{level}[/{color}]",
                    f"[{color}]{bar}[/{color}] {level_name}",
                )

            self.console.print(table)
        else:
            print(f"\n{'=' * 60}")
            print(f"  📊 ASSESSMENT RESULTS")
            print(f"{'=' * 60}")
            print(f"  Overall Score: {overall['score']}/5.0")
            print(f"  Level: {overall['level']} — {level_info['name']}")
            print(f"  {level_info['description']}")
            print(f"  Global equivalent: {level_info['global_era']}")
            print(f"\n  Dimension Breakdown:")
            for dim_id, dim_data in self.scores.items():
                if dim_id.startswith("_"):
                    continue
                score = dim_data["score"]
                level = max(1, min(5, round(score)))
                bar = "█" * level + "░" * (5 - level)
                print(f"    {dim_data['icon']} {dim_data['name']}: {score}/5 {bar}")

    def to_dict(self):
        return {
            "enterprise": self.enterprise_info,
            "scores": self.scores,
            "assessed_at": datetime.now().isoformat(),
        }


# ─── Core: Benchmarking Engine (Claude API + Web Search) ────────────────────

class BenchmarkingEngine:
    """Uses Claude API with web search to find global comparables and proven solutions."""

    def __init__(self, console, api_key=None):
        self.console = console
        self.api_key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        self.client = None
        self.results = {}

        if HAS_ANTHROPIC and self.api_key:
            self.client = anthropic.Anthropic(api_key=self.api_key)

    def is_available(self):
        return self.client is not None

    def search_comparables(self, assessment_data):
        """Find global companies that were at a similar IT maturity stage."""
        if not self.is_available():
            return self._offline_comparables(assessment_data)

        enterprise = assessment_data["enterprise"]
        scores = assessment_data["scores"]
        overall = scores["_overall"]
        level = overall["level"]
        level_info = MATURITY_LEVELS[level]

        # Find weakest and strongest dimensions
        dim_scores = {k: v for k, v in scores.items() if not k.startswith("_")}
        weakest = min(dim_scores, key=lambda k: dim_scores[k]["score"])
        strongest = max(dim_scores, key=lambda k: dim_scores[k]["score"])

        prompt = f"""You are an IT consulting analyst specializing in digital transformation for emerging markets.

I've assessed a company in {enterprise.get('location', 'Cameroon')} with these details:
- **Company**: {enterprise.get('name', 'Unknown')}
- **Sector**: {enterprise.get('sector', 'General')}
- **Size**: {enterprise.get('size', 'small')} ({enterprise.get('employees', 'unknown')} employees)
- **Revenue**: {enterprise.get('annual_revenue', 'unknown')}
- **Years in business**: {enterprise.get('years_in_business', 'unknown')}
- **Main pain point**: {enterprise.get('current_pain', 'general IT improvement')}

**IT Maturity Assessment Results:**
- Overall score: {overall['score']}/5.0 (Level {level}: {level_info['name']})
- Global equivalent era: {level_info['global_era']}
- Weakest area: {dim_scores[weakest]['name']} ({dim_scores[weakest]['score']}/5)
- Strongest area: {dim_scores[strongest]['name']} ({dim_scores[strongest]['score']}/5)

Detailed scores:
{chr(10).join(f"- {v['name']}: {v['score']}/5" for k, v in dim_scores.items())}

**Your task:**
Search the web and provide:

1. **COMPARABLE COMPANIES** (3-5 examples):
   Find real companies in Europe, America, or Asia that were at a similar IT maturity level in their industry and have since transformed. For each:
   - Company name and country
   - What their IT state looked like before transformation
   - What solutions/technologies they adopted
   - The business impact (revenue growth, efficiency gains, etc.)
   - Timeline of their transformation

2. **PROVEN SOLUTIONS TO SELL** (5-8 specific solutions):
   Based on what worked for those comparable companies, recommend specific solutions that could be implemented and sold to this enterprise. For each:
   - Solution name and category
   - Specific products/vendors (prioritize those with Africa presence)
   - Implementation cost range (in FCFA if possible)
   - Expected ROI and timeline
   - Why this specific solution fits this enterprise's maturity level

3. **QUICK WINS** (3 things that can be implemented in under 30 days):
   Immediate, low-cost improvements that show value fast.

4. **GAP ANALYSIS SUMMARY**:
   - Where this company is vs. where it should be for its sector
   - The specific gaps that represent the biggest business opportunities
   - Market sizing: how many similar companies in Cameroon/Africa could need the same solutions

Be specific with real company names, real product names, and realistic cost estimates for the Cameroonian/African market. Use FCFA for pricing where possible."""

        self.console.print()
        if HAS_RICH:
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=self.console,
            ) as progress:
                task = progress.add_task("🔍 Searching global databases for comparable companies...", total=None)
                try:
                    response = self.client.messages.create(
                        model="claude-sonnet-4-20250514",
                        max_tokens=8000,
                        tools=[{"type": "web_search_20250305", "name": "web_search", "max_uses": 10}],
                        messages=[{"role": "user", "content": prompt}],
                    )
                    progress.update(task, description="✅ Analysis complete!")
                except Exception as e:
                    progress.update(task, description=f"⚠️ API call issue: {str(e)[:60]}")
                    return self._offline_comparables(assessment_data)
        else:
            print("\n🔍 Searching global databases for comparable companies...")
            try:
                response = self.client.messages.create(
                    model="claude-sonnet-4-20250514",
                    max_tokens=8000,
                    tools=[{"type": "web_search_20250305", "name": "web_search", "max_uses": 10}],
                    messages=[{"role": "user", "content": prompt}],
                )
            except Exception as e:
                print(f"⚠️ API issue: {e}")
                return self._offline_comparables(assessment_data)

        # Extract text from response
        analysis_text = ""
        for block in response.content:
            if hasattr(block, "text"):
                analysis_text += block.text

        self.results = {
            "analysis": analysis_text,
            "model": "claude-sonnet-4-20250514",
            "searched_at": datetime.now().isoformat(),
        }
        return self.results

    def _offline_comparables(self, assessment_data):
        """Provide offline analysis when API is not available."""
        enterprise = assessment_data["enterprise"]
        scores = assessment_data["scores"]
        overall = scores["_overall"]
        level = overall["level"]
        sector = enterprise.get("sector", "general").lower()

        # Pre-built knowledge base of solutions by maturity level and sector
        solutions_db = {
            1: {
                "comparables": [
                    "Many European SMEs pre-2005 (e.g., German Mittelstand before Industry 4.0)",
                    "Indian SMEs before the Digital India initiative (2010-2015)",
                    "Brazilian micro-enterprises before the Nota Fiscal Eletronica mandate",
                ],
                "quick_wins": [
                    "Set up Google Workspace or Microsoft 365 for email & collaboration (~15,000-50,000 FCFA/user/year)",
                    "Implement WhatsApp Business API for customer communication (free-low cost)",
                    "Basic POS system with mobile money integration (MoMo, Orange Money)",
                ],
                "solutions": [
                    {"name": "Cloud Email & Collaboration", "products": "Google Workspace, Microsoft 365", "cost": "15,000-50,000 FCFA/user/year"},
                    {"name": "Basic Accounting Software", "products": "Wave, QuickBooks, Sage Start", "cost": "Free - 500,000 FCFA/year"},
                    {"name": "POS System", "products": "Loyverse, Square, Custom Android POS", "cost": "100,000 - 1,000,000 FCFA"},
                    {"name": "Basic Website", "products": "WordPress, Wix, Custom site", "cost": "200,000 - 2,000,000 FCFA"},
                    {"name": "Mobile Money Integration", "products": "MTN MoMo API, Orange Money API", "cost": "500,000 - 2,000,000 FCFA setup"},
                ],
            },
            2: {
                "comparables": [
                    "UK SMEs in 2008-2012 adopting cloud (Sage, Xero adoption wave)",
                    "Mexican enterprises during NAFTA digitization push",
                    "Polish SMEs during EU accession digital modernization",
                ],
                "quick_wins": [
                    "Migrate from local servers to cloud (AWS, Azure, or local providers)",
                    "Implement a simple CRM (HubSpot Free, Zoho CRM)",
                    "Set up automated backups and basic disaster recovery",
                ],
                "solutions": [
                    {"name": "Cloud Migration", "products": "AWS, Azure, Google Cloud, local providers (CAMTEL Cloud)", "cost": "1-5M FCFA/year"},
                    {"name": "CRM System", "products": "HubSpot, Zoho, Salesforce Essentials", "cost": "Free - 2M FCFA/year"},
                    {"name": "ERP Lite", "products": "Odoo Community, ERPNext, Sage 50", "cost": "1-10M FCFA"},
                    {"name": "Cybersecurity Basics", "products": "ESET, Bitdefender + firewall", "cost": "500K - 3M FCFA/year"},
                    {"name": "Staff Digital Training", "products": "Custom training, Google Digital Garage", "cost": "2-5M FCFA"},
                ],
            },
            3: {
                "comparables": [
                    "Spanish mid-market companies during 2012-2016 cloud wave",
                    "South African enterprises (Shoprite, Discovery in early digital phases)",
                    "Turkish SMEs during 2015-2019 digital transformation push",
                ],
                "quick_wins": [
                    "Implement business intelligence dashboards (Power BI, Metabase)",
                    "Set up an e-commerce channel or digital ordering system",
                    "Deploy MFA and security awareness training",
                ],
                "solutions": [
                    {"name": "Full ERP Implementation", "products": "Odoo Enterprise, SAP Business One, Oracle NetSuite", "cost": "5-50M FCFA"},
                    {"name": "Business Intelligence", "products": "Power BI, Tableau, Metabase", "cost": "1-5M FCFA/year"},
                    {"name": "E-commerce Platform", "products": "WooCommerce, Shopify, Jumia/vendor marketplace", "cost": "2-10M FCFA"},
                    {"name": "Digital Marketing Suite", "products": "HubSpot, Mailchimp, social media tools", "cost": "1-3M FCFA/year"},
                    {"name": "Process Automation", "products": "Zapier, Make.com, custom workflows", "cost": "1-5M FCFA/year"},
                ],
            },
            4: {
                "comparables": [
                    "Western European mid-caps 2016-2020 (pre-AI transformation)",
                    "Brazilian unicorns (Nubank, iFood in early scaling phase)",
                    "Kenyan tech-forward companies (Safaricom, Twiga Foods)",
                ],
                "quick_wins": [
                    "Implement AI chatbot for customer service",
                    "Set up advanced analytics with predictive capabilities",
                    "Deploy container orchestration (Docker/Kubernetes)",
                ],
                "solutions": [
                    {"name": "AI/ML Integration", "products": "Azure AI, AWS SageMaker, OpenAI API", "cost": "5-20M FCFA"},
                    {"name": "Advanced Cybersecurity", "products": "CrowdStrike, Splunk, managed SOC", "cost": "10-50M FCFA/year"},
                    {"name": "Data Platform", "products": "Snowflake, Databricks, BigQuery", "cost": "5-30M FCFA/year"},
                    {"name": "DevOps Transformation", "products": "GitLab, Jenkins, Kubernetes", "cost": "5-15M FCFA/year"},
                    {"name": "Customer Data Platform", "products": "Segment, mParticle", "cost": "5-20M FCFA/year"},
                ],
            },
            5: {
                "comparables": [
                    "Leading European digital natives (Klarna, Revolut, Adyen)",
                    "US tech companies and digitally-native vertical brands",
                    "Asian super-apps (Grab, Gojek in expansion phase)",
                ],
                "quick_wins": [
                    "Implement generative AI across customer touchpoints",
                    "Launch innovation lab or internal incubator",
                    "Deploy real-time event-driven architecture",
                ],
                "solutions": [
                    {"name": "Generative AI Platform", "products": "Claude API, OpenAI, internal LLMs", "cost": "20-100M FCFA"},
                    {"name": "IoT & Edge Computing", "products": "AWS IoT, Azure IoT Hub", "cost": "20-50M FCFA"},
                    {"name": "Blockchain/DLT", "products": "Hyperledger, Ethereum enterprise", "cost": "10-50M FCFA"},
                    {"name": "Innovation Lab", "products": "Internal, partnerships with startups", "cost": "50-200M FCFA/year"},
                ],
            },
        }

        level_data = solutions_db.get(level, solutions_db[2])

        analysis = f"""# Offline Analysis Report
## (For full web-sourced analysis, set ANTHROPIC_API_KEY environment variable)

### Comparable Companies (Level {level}: {MATURITY_LEVELS[level]['name']})
Companies that were at this stage globally:
"""
        for comp in level_data["comparables"]:
            analysis += f"- {comp}\n"

        analysis += f"""
### Quick Wins (Under 30 Days)
"""
        for qw in level_data["quick_wins"]:
            analysis += f"- {qw}\n"

        analysis += f"""
### Recommended Solutions to Implement & Sell
"""
        for sol in level_data["solutions"]:
            analysis += f"""
**{sol['name']}**
- Products: {sol['products']}
- Estimated Cost: {sol['cost']}
"""

        analysis += f"""
### Gap Analysis
- **Current Level**: {level} ({MATURITY_LEVELS[level]['name']})
- **Target Level**: {min(5, level + 1)} ({MATURITY_LEVELS[min(5, level + 1)]['name']})
- **Global Equivalent**: {MATURITY_LEVELS[level]['global_era']}
- **Sector**: {enterprise.get('sector', 'General')}
- **Key Insight**: Most {enterprise.get('sector', 'companies')} in Cameroon are at Level 1-2.
  Implementing Level {min(5, level + 1)} solutions that are proven in Europe/US creates
  a significant competitive advantage and a consulting/implementation business opportunity.

### Market Opportunity
- There are thousands of similar enterprises in Cameroon alone
- The Central African market (CEMAC) multiplies this opportunity 6x
- Solutions that worked in similar markets (Kenya, Nigeria, South Africa) are most transferable
"""

        self.results = {
            "analysis": analysis,
            "model": "offline-knowledge-base",
            "searched_at": datetime.now().isoformat(),
        }
        return self.results


# ─── Core: Report Generator ─────────────────────────────────────────────────

class ReportGenerator:
    """Generates the final report combining assessment + benchmarking."""

    def __init__(self, console):
        self.console = console

    def display_report(self, assessment_data, benchmark_results):
        """Display the full report."""
        enterprise = assessment_data["enterprise"]
        scores = assessment_data["scores"]
        overall = scores["_overall"]
        level = overall["level"]
        level_info = MATURITY_LEVELS[level]

        self.console.print()
        if HAS_RICH:
            # Header
            self.console.print(Panel(
                f"[bold cyan]{enterprise.get('name', 'Enterprise')}[/bold cyan]\n"
                f"{enterprise.get('sector', '')} | {enterprise.get('location', '')} | "
                f"{enterprise.get('size', '').title()} Enterprise\n\n"
                f"[bold]IT Maturity Level: [{level_info['color']}]"
                f"{level} — {level_info['name']}[/{level_info['color']}][/bold]\n"
                f"Score: {overall['score']}/5.0 | "
                f"Global Equivalent: {level_info['global_era']}",
                title="🌍 IT MATURITY GAP ANALYSIS REPORT",
                subtitle=f"Generated {datetime.now().strftime('%Y-%m-%d %H:%M')}",
                border_style="bold cyan",
                padding=(1, 2),
            ))

            # Analysis
            if benchmark_results.get("analysis"):
                self.console.print()
                self.console.print(Markdown(benchmark_results["analysis"]))
        else:
            print(f"\n{'#' * 60}")
            print(f"  🌍 IT MATURITY GAP ANALYSIS REPORT")
            print(f"{'#' * 60}")
            print(f"  Company: {enterprise.get('name', 'Enterprise')}")
            print(f"  Sector: {enterprise.get('sector', '')}")
            print(f"  Location: {enterprise.get('location', '')}")
            print(f"  Level: {level} — {level_info['name']}")
            print(f"  Score: {overall['score']}/5.0")
            print(f"  Global Equivalent: {level_info['global_era']}")
            if benchmark_results.get("analysis"):
                print(f"\n{benchmark_results['analysis']}")

    def save_report(self, assessment_data, benchmark_results, filename=None):
        """Save the report to a file."""
        enterprise = assessment_data["enterprise"]
        if not filename:
            safe_name = enterprise.get("name", "enterprise").replace(" ", "_").replace("/", "_")
            filename = f"IT_Maturity_Report_{safe_name}_{datetime.now().strftime('%Y%m%d')}"

        # Save JSON (machine-readable)
        json_path = f"{filename}.json"
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump({
                "assessment": assessment_data,
                "benchmarking": benchmark_results,
                "generated_at": datetime.now().isoformat(),
                "agent_version": "1.0.0",
            }, f, indent=2, ensure_ascii=False)

        # Save Markdown (human-readable)
        md_path = f"{filename}.md"
        scores = assessment_data["scores"]
        overall = scores["_overall"]
        level = overall["level"]
        level_info = MATURITY_LEVELS[level]

        with open(md_path, "w", encoding="utf-8") as f:
            f.write(f"# IT Maturity Gap Analysis Report\n\n")
            f.write(f"**Company:** {enterprise.get('name', 'N/A')}\n")
            f.write(f"**Sector:** {enterprise.get('sector', 'N/A')}\n")
            f.write(f"**Location:** {enterprise.get('location', 'N/A')}\n")
            f.write(f"**Size:** {enterprise.get('size', 'N/A')} ({enterprise.get('employees', 'N/A')} employees)\n")
            f.write(f"**Revenue:** {enterprise.get('annual_revenue', 'N/A')}\n")
            f.write(f"**Main Pain Point:** {enterprise.get('current_pain', 'N/A')}\n")
            f.write(f"**Date:** {datetime.now().strftime('%Y-%m-%d')}\n\n")
            f.write(f"---\n\n")
            f.write(f"## Maturity Score: {overall['score']}/5.0\n\n")
            f.write(f"**Level {level}: {level_info['name']}**\n\n")
            f.write(f"{level_info['description']}\n\n")
            f.write(f"**Global equivalent era:** {level_info['global_era']}\n\n")
            f.write(f"### Dimension Scores\n\n")
            f.write(f"| Dimension | Score | Level |\n")
            f.write(f"|-----------|-------|-------|\n")
            for k, v in scores.items():
                if not k.startswith("_"):
                    lvl = max(1, min(5, round(v["score"])))
                    f.write(f"| {v['icon']} {v['name']} | {v['score']}/5 | {MATURITY_LEVELS[lvl]['name']} |\n")
            f.write(f"\n---\n\n")
            f.write(f"## Global Benchmarking & Recommended Solutions\n\n")
            f.write(benchmark_results.get("analysis", "No analysis available."))
            f.write(f"\n\n---\n\n")
            f.write(f"*Generated by IT Maturity Gap Analyzer Agent v1.0*\n")

        return json_path, md_path


# ─── Main: Agent Orchestrator ────────────────────────────────────────────────

class MaturityAgent:
    """Main orchestrator that ties everything together."""

    def __init__(self):
        self.console = get_console()
        self.assessment = AssessmentEngine(self.console)
        self.benchmarking = BenchmarkingEngine(self.console)
        self.report = ReportGenerator(self.console)

    def show_banner(self):
        if HAS_RICH:
            self.console.print(Panel(
                "[bold cyan]IT MATURITY GAP ANALYZER[/bold cyan]\n\n"
                "Evaluate any enterprise's IT maturity level,\n"
                "find global companies that were at the same stage,\n"
                "and discover proven solutions you can implement & sell.\n\n"
                "[dim]Built for Cameroon & emerging markets[/dim]",
                border_style="bold blue",
                padding=(1, 4),
            ))
        else:
            print("\n" + "=" * 55)
            print("  IT MATURITY GAP ANALYZER")
            print("  Evaluate. Compare. Sell proven solutions.")
            print("=" * 55)

        self.console.print()
        if self.benchmarking.is_available():
            if HAS_RICH:
                self.console.print("  [green]✓[/green] Claude API connected — web search enabled for real-time benchmarking")
            else:
                print("  ✓ Claude API connected — web search enabled")
        else:
            if HAS_RICH:
                self.console.print("  [yellow]![/yellow] No ANTHROPIC_API_KEY found — using offline knowledge base")
                self.console.print("  [dim]  Set ANTHROPIC_API_KEY env variable for live web search & AI analysis[/dim]")
            else:
                print("  ! No ANTHROPIC_API_KEY — using offline knowledge base")
                print("    Set ANTHROPIC_API_KEY env variable for full analysis")

    def run(self):
        """Run the full agent workflow."""
        self.show_banner()

        # Phase 1: Collect enterprise info
        enterprise_info = self.assessment.collect_enterprise_info()

        # Phase 2: Run maturity assessment
        scores = self.assessment.run_assessment()

        # Phase 3: Show assessment results
        self.assessment.display_results()

        # Phase 4: Run benchmarking
        self.console.print()
        if HAS_RICH:
            self.console.print(Panel(
                "[bold]Now searching for global comparables and proven solutions...[/bold]\n"
                "This will find companies worldwide that were at the same IT maturity\n"
                "level and identify what solutions they adopted.",
                title="🌍 Global Benchmarking",
                border_style="blue",
            ))
        else:
            print("\n🌍 Searching for global comparables and solutions...")

        assessment_data = self.assessment.to_dict()
        benchmark_results = self.benchmarking.search_comparables(assessment_data)

        # Phase 5: Display full report
        self.report.display_report(assessment_data, benchmark_results)

        # Phase 6: Save report
        self.console.print()
        save = True
        if HAS_RICH:
            save = Confirm.ask("\n  💾 Save report to files?", default=True)
        else:
            resp = input("\n  💾 Save report to files? (Y/n): ").strip().lower()
            save = resp != "n"

        if save:
            json_path, md_path = self.report.save_report(assessment_data, benchmark_results)
            self.console.print()
            if HAS_RICH:
                self.console.print(Panel(
                    f"[green]Reports saved:[/green]\n"
                    f"  📄 Markdown: [bold]{md_path}[/bold]\n"
                    f"  📊 JSON:     [bold]{json_path}[/bold]",
                    title="💾 Saved",
                    border_style="green",
                ))
            else:
                print(f"\n  Reports saved:")
                print(f"    📄 {md_path}")
                print(f"    📊 {json_path}")

        # Phase 7: Next steps
        self.console.print()
        if HAS_RICH:
            self.console.print(Panel(
                "[bold]What to do next:[/bold]\n\n"
                "1. [cyan]Review the report[/cyan] — identify the top 3 gaps\n"
                "2. [cyan]Package solutions[/cyan] — create proposals for the quick wins\n"
                "3. [cyan]Price your services[/cyan] — implementation + training + support\n"
                "4. [cyan]Find more clients[/cyan] — run this assessment on other companies\n"
                "5. [cyan]Build a portfolio[/cyan] — each implementation becomes a case study\n\n"
                "[dim]Pro tip: The gap between Level 1-2 and Level 3 is where most\n"
                "Cameroonian enterprises are. Master those solutions first.[/dim]",
                title="🚀 Next Steps",
                border_style="cyan",
            ))
        else:
            print("\n🚀 Next Steps:")
            print("  1. Review the report — identify top 3 gaps")
            print("  2. Package solutions — create proposals for quick wins")
            print("  3. Price your services — implementation + training + support")
            print("  4. Find more clients — run this assessment on other companies")
            print("  5. Build a portfolio — each implementation becomes a case study")

    def run_batch(self, filepath):
        """Run assessment from a JSON file (non-interactive)."""
        with open(filepath, "r") as f:
            data = json.load(f)

        self.show_banner()
        self.assessment.enterprise_info = data.get("enterprise", {})

        # Auto-fill scores if provided
        if "scores" in data:
            self.assessment.scores = data["scores"]
        else:
            self.assessment.run_assessment()

        self.assessment.display_results()
        assessment_data = self.assessment.to_dict()
        benchmark_results = self.benchmarking.search_comparables(assessment_data)
        self.report.display_report(assessment_data, benchmark_results)
        json_path, md_path = self.report.save_report(assessment_data, benchmark_results)
        print(f"\nReports saved: {md_path}, {json_path}")


# ─── Entry Point ─────────────────────────────────────────────────────────────

def main():
    if "--help" in sys.argv or "-h" in sys.argv:
        print(__doc__)
        sys.exit(0)

    agent = MaturityAgent()

    if "--batch" in sys.argv:
        idx = sys.argv.index("--batch")
        if idx + 1 < len(sys.argv):
            agent.run_batch(sys.argv[idx + 1])
        else:
            print("Error: --batch requires a JSON file path")
            sys.exit(1)
    else:
        try:
            agent.run()
        except KeyboardInterrupt:
            print("\n\n  Assessment cancelled. Progress was not saved.")
            sys.exit(0)


if __name__ == "__main__":
    main()
