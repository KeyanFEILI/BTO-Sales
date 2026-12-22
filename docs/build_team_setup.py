"""Rebuild the BTO Sales onboarding PDF. Maintenance only; requires ReportLab."""
import json
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, PageBreak

ROOT = Path(__file__).resolve().parents[1]
VERSION = json.loads((ROOT / 'plugin.json').read_text(encoding='utf-8'))['version']
DATE = '22 December 2026'
SOURCE = 'https://github.com/KeyanFEILI/BTO-Sales'
MARKET = 'bto-sales-marketplace'
PLUGIN = 'bto-sales@' + MARKET
TEAL = colors.HexColor('#00665F')
INK = colors.HexColor('#203239')
STYLES = {
    'title': ParagraphStyle('Title', fontName='Helvetica-Bold', fontSize=25, leading=29,
                            textColor=TEAL, spaceAfter=13),
    'sub': ParagraphStyle('Subtitle', fontName='Helvetica', fontSize=11, leading=15,
                          textColor=INK, spaceAfter=15),
    'h': ParagraphStyle('Heading', fontName='Helvetica-Bold', fontSize=13, leading=17,
                        textColor=TEAL, spaceBefore=12, spaceAfter=6, keepWithNext=True),
    'body': ParagraphStyle('Body', fontName='Helvetica', fontSize=10.5, leading=13,
                           textColor=INK, spaceAfter=7),
    'box': ParagraphStyle('Prompt', fontName='Helvetica', fontSize=10.2, leading=14,
                          textColor=INK, backColor=colors.HexColor('#EDF6F4'),
                          borderPadding=10, spaceBefore=7, spaceAfter=15),
    'code': ParagraphStyle('Code', fontName='Courier', fontSize=8, leading=11,
                           textColor=INK, spaceAfter=7),
    'small': ParagraphStyle('Small', fontName='Helvetica', fontSize=8.5, leading=11,
                            textColor=INK, spaceAfter=6),
}


def p(text, style='body'):
    return Paragraph(text, STYLES[style])


def command(text):
    return p(escape(text), 'code')


def footer(canvas, doc):
    canvas.setStrokeColor(TEAL)
    canvas.line(1.8 * cm, 1.5 * cm, 19.2 * cm, 1.5 * cm)
    canvas.setFont('Helvetica', 8)
    canvas.setFillColor(INK)
    canvas.drawString(1.8 * cm, 1.05 * cm,
                      f'BTO Sales | Guide checked against v{VERSION} | {DATE}')
    canvas.drawRightString(19.2 * cm, 1.05 * cm, str(doc.page))


def build():
    story = [
        p('Set up BTO Sales', 'title'),
        p('Set up the Company Finder skill for your team.', 'sub'),
        p('1. Check repository access', 'h'),
        p(f'Open <link href="{SOURCE}" color="#00665F">KeyanFEILI/BTO-Sales</link> '
          'with your own GitHub account. This repository is private. If you cannot open it, '
          'ask Keyan FEILI for access and accept the invitation. A guide or install link does not grant access.'),
        p('2. Open a local Codex chat', 'h'),
        p('Use the Codex desktop app or a supported Codex CLI environment with command execution. '
          'Allow Codex to run the setup commands through your normal approval controls. '
          'Complete any required GitHub sign-in yourself; do not paste passwords or tokens into chat.'),
        p('3. Drop this PDF into Codex', 'h'),
        p('Attach this PDF and send the message below. The agent installation checklist is on '
          'page 2; first-use checks and updates are on page 3.'),
        p('Set up BTO Sales using all three pages of this guide. Inspect and reuse my existing '
          'installation where possible, register the correct Git marketplace, install or update '
          'the plugin, and verify its source, enabled version and Company Finder skill. Guide any '
          'sign-in that needs my input. Keep BTO HR and unrelated plugins intact. Report what '
          'is verified, any blockers, and when I should start a new chat. Do not begin live prospecting.', 'box'),
        p('4. Start a new chat after installation', 'h'),
        p('Select <b>BTO Sales / Company Finder</b> where available, or send <b>Use $company-finder</b>. '
          'The technical skill name is <b>bto-sales:company-finder</b>. A new chat is needed to load '
          'newly installed or updated instructions.'),
        p('What happens next', 'h'),
        p('Choose services and company filters in the clickable form: checkboxes, choices, '
          'revenue dropdowns and optional text. Click <b>Find eligible companies</b> to submit. Company Finder checks company '
          'eligibility, then researches two verified LinkedIn contacts per relevant company and shows '
          'one copyable table in chat. It sends no outreach and makes no CRM changes.'),
        p('Need help?', 'h'),
        p('Contact Keyan for repository access. Ask Codex to identify any Git authentication, '
          'plugin support or public-research access blocker separately.'),
        PageBreak(),
        p('Agent installation checklist', 'title'),
        p('For the local Codex agent when the user requests setup. Complete page 3 as well.', 'sub'),
        p('1. Inspect the environment and Git access', 'h'),
        p('Use an existing Git installation and plugin-capable Codex CLI. The form runs in the '
          'chat; its file-copy/prefill helper uses Python 3.9+ or equivalent file tools. '
          'Inspect the installed CLI help if syntax differs. Guide supported '
          'installation or user-controlled sign-in for missing tools. Verify Git access '
          'non-interactively; browser access alone is insufficient. Never request, print or store credentials.'),
        command(f'git ls-remote {SOURCE}.git refs/heads/main'),
        p('2. Inspect current marketplace and plugin state', 'h'),
        command('codex plugin marketplace list --json'),
        command('codex plugin list --json'),
        p(f'Reuse <b>{MARKET}</b> only when it points to <b>{SOURCE}.git</b> '
          '(the same URL without .git is equivalent), tracking <b>main</b>. If a local-path '
          'registration exists, use the supported migration flow to the intended Git source. '
          'Preserve private files and unrelated installations. Do not create duplicate copies.'),
        p('3. Register if absent, refresh, then install', 'h'),
        command(f'codex plugin marketplace add {SOURCE}.git --ref main'),
        p('Run the registration command only if the intended marketplace is absent. Then:', 'small'),
        command(f'codex plugin marketplace upgrade {MARKET}'),
        command(f'codex plugin add {PLUGIN} --json'),
        command(f'codex plugin list --marketplace {MARKET} --json'),
        p('4. Verify the installed package', 'h'),
        p('Read <b>plugin.json</b> from the refreshed marketplace root. Its version is the '
          f'authority; this guide was checked against <b>{VERSION}</b>. Verify one installed '
          f'<b>{PLUGIN}</b> entry, enabled and matching that manifest version. '
          'If an existing install remains older, use the supported update/reinstall flow and verify again. '
          'A marketplace refresh alone is not proof of a plugin update.'),
        p('Check that the installed package contains <b>skills/company-finder/SKILL.md</b>, '
          '<b>assets/questionnaire.html</b>, and the questionnaire/service references inside that skill. '
          'Avoid installing a second standalone Company Finder skill. Preserve any older copy until '
          'the plugin is verified; resolve duplicates without discarding private records.'),
        p('5. Research tools and scope', 'h'),
        p('Verify that supported public web research tools are available, using a read-only source '
          'check if needed. LinkedIn profile verification uses supported access and may be limited '
          'by sign-in or public visibility. Report that limitation; do not claim installation grants '
          'profile or financial-database access. This release has no custom server or update hook.'),
        PageBreak(),
        p('First use and updates', 'title'),
        p('Verify the new-chat experience, then keep the registered Git installation current.', 'sub'),
        p('1. Run a minimal first-use check', 'h'),
        p('After installation, ask the user to start a new chat and send:'),
        p('Use $company-finder. Show the Company Finder form and wait for my submission. '
          'Do not begin company or contact research yet.', 'box'),
        p('Always create the form in this chat\'s writable visualization/work directory, even '
          'without prefills. Never render the plugin-cache source. Confirm all seven fields, '
          'optional text, multiple service selection and revenue-bound validation. Stop before '
          'submitting. If Visualization unavailable appears, switch immediately to native '
          'clickable questions and retain known answers; prose alone does not pass this check.'),
        p('2. Return companies and contacts together', 'h'),
        p('After the user answers, qualify the specific company or office operator using its own '
          'verified revenue and any selected employee filter. Research every selected service, '
          'target 10 qualified companies by default or assess all supplied names. Screen a wider '
          'pool in batches and move on after one focused follow-up cannot verify a candidate. '
          'Use a copyable company table: legal name, sector, HQ/office, own revenue/year, dated '
          'service signal and sources. PMO covers IT, business transformation and their bridge; '
          'construction or industrial delivery alone does not qualify. Continue to contacts unless '
          'the user explicitly requests company-only research or an approval pause.'),
        p('Return two unique verified LinkedIn contacts per relevant company in one copyable chat '
          'table, one contact per row. Include company facts, service signal, contact name, '
          'current role, visible clickable LinkedIn URL and sources. Report shortfalls; never '
          'invent contacts. Generate downloadable files only when requested.'),
        p('3. Update from the registered Git source', 'h'),
        command(f'codex plugin marketplace upgrade {MARKET}'),
        command(f'codex plugin list --marketplace {MARKET} --json'),
        p('Compare the enabled installed version with the refreshed <b>plugin.json</b>. If needed, '
          'use the supported plugin update/reinstall flow, then list and verify again:'),
        command(f'codex plugin add {PLUGIN} --json'),
        p('Start a new chat after a verified update. Updates are requested through this marketplace '
          'flow; this release has no automatic startup updater. Keep prospect records and '
          'credentials outside Git and outside replaceable plugin caches.'),
        p('Acceptance report', 'h'),
        p('Report source/ref, enabled version/manifest match, packaged files, research-tool access '
          'and the new-chat form check. Mark each verified, pending or blocked. An untested new '
          'chat stays pending. This installation check does not include live prospecting.'),
        p('References and recovery', 'h'),
        p(f'<link href="{SOURCE}" color="#00665F">BTO Sales repository and current README</link><br/>'
          '<link href="https://learn.chatgpt.com/docs/plugins" color="#00665F">Official plugin guide</link><br/>'
          'For access or installation failures, identify the failing command and supported next '
          'step. Preserve a working installation and private files while resolving the blocker.', 'small'),
    ]
    target = ROOT / 'docs' / 'BTO_Sales_Team_Setup.pdf'
    doc = SimpleDocTemplate(str(target), pagesize=(21 * cm, 29.7 * cm),
                            leftMargin=1.8 * cm, rightMargin=1.8 * cm,
                            topMargin=1.6 * cm, bottomMargin=2 * cm,
                            title='BTO Sales Team Setup', author='BTO Sales')
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    print(target)


if __name__ == '__main__':
    build()
