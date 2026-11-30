from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'deliverables'
ASSETS = OUT / '.enhancement_document_assets'
ASSETS.mkdir(exist_ok=True)
NAVY, PANEL, LINE = '#091321', '#112235', '#2a4559'
CYAN, WHITE, MUTED, AMBER = '#40d5cf', '#ecf4ff', '#aec3d8', '#efbd68'
FONTDIR = Path('C:/Windows/Fonts')
def font(size=28, bold=False):
    return ImageFont.truetype(str(FONTDIR / ('arialbd.ttf' if bold else 'arial.ttf')), size)
def txt(d,xy,t,size=28,color=WHITE,bold=False):
    d.text(xy,t,font=font(size,bold),fill=color)
def rect(d,box,fill=PANEL,outline=LINE,r=14):
    d.rounded_rectangle(box,radius=r,fill=fill,outline=outline,width=2)
def arrow(d,x1,y,x2,color='#42879b'):
    d.line((x1,y,x2,y),fill=color,width=4)
    d.polygon([(x2,y),(x2-13,y-8),(x2-13,y+8)],fill=color)
def flow(name,labels,sub=None):
    im=Image.new('RGB',(1440,180),'#f2f6fa'); d=ImageDraw.Draw(im)
    n=len(labels); margin=12; gap=40; w=(1440-2*margin-gap*(n-1))//n
    for i,label in enumerate(labels):
        x=margin+i*(w+gap)
        rect(d,(x,18,x+w,128),'#e7eff5','#c0d0dd',12)
        lines=label.split('\n')
        for j,t in enumerate(lines):
            f=font(27,True); tw=d.textlength(t,font=f)
            txt(d,(x+(w-tw)/2,41+j*32),t,27,'#142c43',True)
        if i<n-1: arrow(d,x+w+4,72,x+w+gap-5)
    if sub: txt(d,(16,143),sub,24,'#415970')
    im.save(ASSETS/name)

flow('old_flow.png',['Upload and\npreserve','Parse and\nnormalize','Calculate facts\nand retrieve','AI findings\nand review'],
     'Existing pipeline includes calculated facts and source references')
flow('e1_flow.png',['Normalize\nidentifiers','Link by session\nand job IDs','Reconcile\nmeasurements','Publish chains\nand sources'],
     'Proposed E1   Same evidence and rule version produce the same structured result')
flow('e2_flow.png',['Select evidence\nprofile','Validate files\nand fields','Check expected\ntime coverage','List gaps and\ncollection needs'],
     'Proposed E2   Readiness is measured against declared requirements')
flow('combined_flow.png',['Upload\nevidence','E2 readiness\nand gaps','E1 export\nreconstruction','Existing review\nand AI explanation'],
     'Recommended sequence   Build E2 first   Add E1 when identifiers and source semantics are validated')

# Actual repository screenshot, cropped only to show the main review area.
im=Image.open(ROOT/'.ui-grounded-review.png')
im.crop((280,270,1420,790)).save(ASSETS/'current_review.png')

def shell(title,subtitle,selected):
    im=Image.new('RGB',(1440,580),NAVY); d=ImageDraw.Draw(im)
    d.rectangle((0,0,224,580),fill='#0d1a2a'); d.line((224,0,224,580),fill=LINE,width=2)
    txt(d,(23,22),'KPMG SOC',29,CYAN,True)
    for y,label in [(96,'Home'),(151,'Add Evidence'),(206,'Review Investigation')]:
        if label==selected: rect(d,(12,y-9,211,y+43),'#14353d','#28636b',8)
        txt(d,(25,y),label,22,CYAN if label==selected else MUTED)
    txt(d,(252,20),'Security Incident Investigation Agent',29,WHITE,True)
    txt(d,(252,76),title,36,WHITE,True)
    txt(d,(252,124),subtitle,25,MUTED)
    return im,d

im,d=shell('Export reconstruction','Case DEMO 07   |   Export job J31   |   Rules export-v1','Review Investigation')
txt(d,(254,178),'Overview     Evidence readiness     Export reconstruction',25,CYAN,True)
cards=[(254,'08:55 UTC','LOGIN','Account analyst_07','Session S42'),(644,'09:01 UTC','DATABASE READ','12,000 rows read','Session S42'),(1034,'09:04 UTC','EXPORT COMPLETE','10,000 rows written','Job J31 / S42')]
for x,t,a,v,s in cards:
    rect(d,(x,225,x+355,395)); txt(d,(x+18,241),t,23,MUTED); txt(d,(x+18,279),a,26,CYAN,True)
    txt(d,(x+18,321),v,26,WHITE,True);txt(d,(x+18,362),s,24,MUTED)
arrow(d,614,309,636);arrow(d,1004,309,1026)
txt(d,(258,422),'Link basis   Exact session ID S42 and recorded job ID J31',27,WHITE,True)
txt(d,(258,466),'Volume check   Read and export counts differ; query filtering needs review',25,AMBER)
rect(d,(254,513,1389,564),'#10303a','#28636b',8)
txt(d,(273,526),'View source rows     |     View matching rules     |     Ask SIIA to explain',25,CYAN)
im.save(ASSETS/'e1_ui.png')

im,d=shell('Evidence readiness','Profile Data export v1   |   Requested window 08:00 to 10:00 UTC','Add Evidence')
txt(d,(254,177),'Overview     Evidence readiness     Export reconstruction',25,CYAN,True)
rect(d,(254,224,1389,288),'#30291d','#73603a',9)
txt(d,(274,241),'PARTIAL   2 of 3 required sources supplied   |   Export audit log missing',27,AMBER,True)
for y,source,status,col in [(317,'Authentication log','Present / session_id missing',AMBER),(370,'Database audit log','Present / required fields valid',CYAN),(423,'Export job audit log','Missing / request from source owner',AMBER)]:
    d.line((257,y+41,1387,y+41),fill=LINE,width=1);txt(d,(272,y),source,27,WHITE,True);txt(d,(744,y),status,25,col)
txt(d,(270,485),'Cannot confirm export completion or exported volume from these sources.',25,MUTED)
rect(d,(255,527,744,569),'#17454b','#28636b',8);txt(d,(273,535),'Download collection checklist',24,CYAN,True)
txt(d,(790,535),'Continue with visible limitations',24,MUTED)
im.save(ASSETS/'e2_ui.png')

doc=Document();sec=doc.sections[0]
sec.page_width=Inches(8.27);sec.page_height=Inches(11.69)
sec.top_margin=Inches(.59);sec.bottom_margin=Inches(.58);sec.left_margin=Inches(.65);sec.right_margin=Inches(.65)
sec.footer_distance=Inches(.24)
styles=doc.styles
for style in styles:
    for border in list(style.element.iter(qn('w:pBdr'))):
        border.getparent().remove(border)
for n in ['Normal','Title','Subtitle','Heading 1','Heading 2','Heading 3']:
    styles[n].font.name='Calibri';styles[n].font.color.rgb=RGBColor(0,0,0)
styles['Normal'].font.size=Pt(10.5)
styles['Normal'].paragraph_format.space_after=Pt(6)
styles['Normal'].paragraph_format.line_spacing=1.06
styles['Title'].font.size=Pt(25);styles['Title'].font.bold=True
styles['Title'].paragraph_format.space_after=Pt(7)
styles['Subtitle'].font.size=Pt(10)
styles['Heading 1'].font.size=Pt(20);styles['Heading 1'].paragraph_format.space_after=Pt(8)
styles['Heading 2'].font.size=Pt(12);styles['Heading 2'].font.bold=True
styles['Heading 2'].paragraph_format.space_before=Pt(8);styles['Heading 2'].paragraph_format.space_after=Pt(4)
styles['Caption'].font.size=Pt(8.5);styles['Caption'].font.color.rgb=RGBColor.from_string('526276')
styles['Caption'].paragraph_format.space_after=Pt(6)

def p(text,boldlead=None,style=None):
    a=doc.add_paragraph(style=style)
    if boldlead and text.startswith(boldlead): a.add_run(boldlead).bold=True;a.add_run(text[len(boldlead):])
    else:a.add_run(text)
    return a
def heading(t):doc.add_heading(t,2)
def figure(name,caption,width=6.95):
    a=doc.add_paragraph();a.paragraph_format.space_after=Pt(2)
    a.add_run().add_picture(str(ASSETS/name),width=Inches(width))
    p(caption,style='Caption')
def table(headers,rows,widths,fontsize=9):
    t=doc.add_table(rows=1,cols=len(headers));t.alignment=WD_TABLE_ALIGNMENT.CENTER;t.autofit=False
    for c,w in zip(t.columns,widths):c.width=Inches(w)
    for j,h in enumerate(headers):t.rows[0].cells[j].text=h
    for row in rows:
        cells=t.add_row().cells
        for c,v in zip(cells,row):c.text=v
    for i,row in enumerate(t.rows):
        pr=row._tr.get_or_add_trPr();pr.append(OxmlElement('w:cantSplit'))
        if i==0:pr.append(OxmlElement('w:tblHeader'))
        for j,c in enumerate(row.cells):
            c.width=Inches(widths[j]);c.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
            cp=c._tc.get_or_add_tcPr();sh=OxmlElement('w:shd');sh.set(qn('w:fill'),'17344D' if i==0 else ('F0F5F9' if i%2==0 else 'FFFFFF'));cp.append(sh)
            borders=OxmlElement('w:tcBorders')
            for edge in ['top','left','bottom','right']:
                e=OxmlElement('w:'+edge);e.set(qn('w:val'),'single');e.set(qn('w:sz'),'4');e.set(qn('w:color'),'D9D9D9');borders.append(e)
            cp.append(borders)
            margins=OxmlElement('w:tcMar')
            for edge in ['top','left','bottom','right']:
                e=OxmlElement('w:'+edge);e.set(qn('w:w'),'80');e.set(qn('w:type'),'dxa');margins.append(e)
            cp.append(margins)
            for a in c.paragraphs:
                a.paragraph_format.space_after=Pt(2);a.paragraph_format.space_before=Pt(2);a.paragraph_format.line_spacing=1.0
                for r in a.runs:r.font.size=Pt(fontsize);r.font.bold=i==0;r.font.color.rgb=RGBColor.from_string('FFFFFF' if i==0 else '172A3C')
    doc.add_paragraph().paragraph_format.space_after=Pt(0)
    return t
def page(title):doc.add_page_break();doc.add_heading(title,1)
def hyperlink(a,label,url):
    link=OxmlElement('w:hyperlink');link.set(qn('r:id'),a.part.relate_to(url,'http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink',is_external=True))
    r=OxmlElement('w:r');pr=OxmlElement('w:rPr');color=OxmlElement('w:color');color.set(qn('w:val'),'145B86');pr.append(color);r.append(pr);tx=OxmlElement('w:t');tx.text=label;r.append(tx);link.append(r);a._p.append(link)

foot=sec.footer.paragraphs[0];foot.alignment=WD_ALIGN_PARAGRAPH.RIGHT
r=foot.add_run('SIIA enhancement proposal  |  ');r.font.size=Pt(8)
field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');foot._p.append(field)

doc.add_paragraph('Security Incident Investigation POC\nEnhancement Assessment',style='Title')
p('Technical proposal for the team lead   |   25 November 2026',style='Subtitle')
p('Recommendation: build Evidence Readiness first, then add Data Export Reconstruction when source identifiers are available. Readiness offers the clearest operational differentiation; reconstruction offers the strongest depth for the original export incident use case.',boldlead='Recommendation:')
heading('Current POC and the proposed change')
p('The existing POC already preserves uploaded evidence, normalizes records, calculates full-snapshot facts, retrieves relevant events and supports cited findings, analyst questions and saved runs. Its main summary is composed from calculated facts. The enhancements extend this foundation; they do not introduce evidence grounding for the first time. [3]')
figure('old_flow.png','Figure 1  Existing workflow from repository documentation and backend code')
figure('current_review.png','Figure 2  Existing POC review screen from the repository screenshot with the main review area cropped')
heading('Two different analyst questions')
p('Enhancement 1 asks: Which recorded session and export job belong together, and do their measurements agree? Enhancement 2 asks: Do we have the required evidence to answer the investigation questions, and what must we collect next?')
p('Daybreak Blue supports defensive investigation; Red focuses on advanced authorized testing. These are access tiers, not two directly comparable standalone applications. Both proposals retain some potential overlap with Blue. The comparisons on page 4 are qualitative judgments, not measured product benchmarks. [1, 2]')

page('Enhancement 1 Data Export Reconstruction')
p('Purpose: reconstruct a defensible sequence from account to session, database activity and export job. Analysts can inspect why records were connected and which recorded quantities can be compared.',boldlead='Purpose:')
figure('e1_flow.png','Figure 3  Proposed reconstruction pipeline executed in code before AI explanation')
heading('Processing and evidence rules')
p('Add adapters for the actual authentication, database and export schemas. Normalize session ID, query ID, job ID, job status, destination and measurement units where present. Preserve source-specific meaning, raw values and source locators. Original fields are retained today, but session and job identifiers are not normalized first-class fields in the current event model. [3]')
p('Use explicit identifiers and documented scope to establish links. Account and timestamp proximity alone produce candidate links, not confirmed chains. Handle clock uncertainty, duplicate events, retries and failed or partial jobs. Keep database reads, exported rows and transferred bytes separate; sum only compatible measurements under a documented counting rule.')
figure('e1_ui.png','Figure 4  Proposed UI mockup using the POC visual style with illustrative case values')
heading('Analyst experience and acceptance')
p('Add an Export reconstruction tab to Review Investigation. Each chain shows the matching rule, recorded outcome, quantity and clickable source rows. A volume difference requests review; it does not automatically prove missing data or exfiltration. A completed export also does not establish malicious intent or external delivery.')
p('Acceptance: a reviewed fixture produces the expected chain and totals; a retry is not counted twice; missing session IDs stay unresolved; changed input order does not change the structured result; every derived link opens its sources. Version the rules, configuration and evidence snapshot. AI explains the output without determining joins or arithmetic.',boldlead='Acceptance:')
p('Overlap implication: moderate conceptual overlap with Blue remains because reconstruction supports investigation. The added distinction is the organization-specific processing contract and reproducible evidence links. Red remains a low direct fit because no penetration testing is added.',boldlead='Overlap implication:')

page('Enhancement 2 Evidence Readiness Checker')
p('Purpose: show whether uploaded evidence meets a declared investigation profile before detailed analysis begins. The main output is a testable collection and quality report, extending today\'s parser warnings and investigation gap messages. [3]',boldlead='Purpose:')
figure('e2_flow.png','Figure 5  Proposed readiness checks run against source requirements and an analyst-selected time window')
heading('Checks and the meaning of readiness')
p('Define a versioned profile listing required and optional sources, required fields, acceptable formats, requested time window and checks relevant to each investigation question. Validate decoding, parse failures, field presence, timestamp validity and likely duplicates. Reuse preserved file hashes to identify repeat uploads without removing the original evidence.')
p('Compare supplied coverage with the requested window. Flag a probable logging gap only when expected cadence, heartbeat or sequence information supports that conclusion; quiet periods in event-driven logs are not proof of missing logs. Distinguish supplied coverage, unknown coverage and a failed requirement. Ready means the declared requirements passed, not that every relevant event was captured.')
figure('e2_ui.png','Figure 6  Proposed readiness UI with a missing-source example and illustrative status values')
heading('Analyst experience and acceptance')
p('Place Evidence readiness after Add Evidence and expose the same report during review. Use Ready, Partial and Insufficient statuses with explicit reasons rather than an unexplained percentage. Map each failed check to the question it limits, such as confirming export completion. Generate a collection checklist containing the source, fields, time range and configured collection owner.')
p('Acceptance: omitting a required file changes readiness; invalid times are reported; an unknown logging cadence stays unknown; collecting the missing source updates the report while preserving prior results. Permit analysis with visible limitations when usable evidence exists; readiness should not unnecessarily prevent urgent investigation.',boldlead='Acceptance:')
p('Overlap implication: low to moderate conceptual overlap for this new module, with the clearest differentiation when requirements and checks are specific to the organization. Blue could still help identify missing evidence or explain the report. The existing AI investigation capability continues to overlap; Red stays a low direct fit.',boldlead='Overlap implication:')

page('Comparison with the current POC and Daybreak')
heading('What changes relative to the current application')
table(['Capability','Current POC','Add reconstruction','Add readiness'],[
('Evidence and sources','Preserved originals, hashes and locators','Reuse for each chain edge','Reuse for each quality check'),
('Calculations','Full-snapshot activity facts and totals','Job-aware counts with explicit retry rules','Requirement checks and coverage measures'),
('Relationships','Correlations and a retrieved-event timeline','Session and job chains with rule provenance','Source-to-question requirement mapping'),
('Missing information','Parsing warnings and investigation gaps','Missing identifiers and conflicting chains','Pre-analysis checklist against a profile'),
('Primary UI addition','Upload, findings and SIIA conversation','Export reconstruction tab','Evidence readiness step and report'),
],[1.10,1.92,1.96,1.97],9)
heading('How much overlap is reduced')
p('Basis: compare the primary job and the new module\'s responsibility with Blue\'s documented defensive investigation scope and Red\'s authorized testing scope. Labels describe direct functional similarity, not exclusive capability or a measured percentage. No like-for-like Daybreak workflow benchmark was performed. [1, 2]')
table(['POC scenario','Blue overlap in added module','Whole POC overlap with Blue','Red direct overlap'],[
('Current POC','Not applicable','Substantial in investigation and explanation','Low'),
('Current plus reconstruction','Moderate','Substantial remains; differentiation improves through specialized processing','Low'),
('Current plus readiness','Low to moderate','Substantial remains; evidence preparation becomes a distinct purpose','Low'),
('Current plus both','Low to moderate for readiness; moderate for reconstruction','Broader owned workflow; original investigation overlap remains','Low'),
],[1.30,1.65,2.95,1.05],9)
heading('Which enhancement is best')
p('For the stated goal of less direct overlap, choose Evidence Readiness first. It has a clearer operational purpose outside general incident interpretation and can reuse existing parser metadata. This advantage depends on implementing source requirements, coverage semantics and collection outputs, rather than just asking AI what logs are missing.')
p('For stronger export-investigation depth, choose Reconstruction. It directly addresses the original case, but needs richer identifiers and careful source semantics. Combining both offers the most complete workflow. Adding either feature does not mathematically reduce existing overlap; it increases the value delivered by specialized application logic.')
p('Public positioning does not verify whether an equivalent built-in Daybreak workflow exists. Neither recommendation should be presented as proof that Blue cannot perform similar tasks. Red being a low fit for this use case is a scope distinction, not a capability limitation. [1, 2]')

page('Delivery sequence and explanation for the lead')
figure('combined_flow.png','Figure 7  Proposed combined workflow preserves the existing review and explanation experience')
heading('Proposed implementation sequence')
p('First establish one evidence profile with the SOC lead and source owners. Agree required fields, time-window expectations, logging cadence where applicable and the meaning of export success. Build the readiness checks and checklist using existing evidence metadata, parser warnings and immutable run snapshots.')
p('Next add normalized session and export-job fields, adapter rules and a versioned reconstruction result. Process all usable events in the selected snapshot for checks and calculations; the existing bounded retrieval sample is for AI context, not the input limit for these engines. Persist checks, chain edges, rule versions and source references alongside the run. [3]')
p('Then expose the readiness report and reconstruction tab. Keep structured results available independently of AI explanation. Validate on analyst-reviewed complete, partial, duplicate, conflicting and ambiguous fixtures before a pilot. This is a proposed sequence; delivery dates depend on source formats and team capacity.')
heading('How to demonstrate value')
p('Compare matched cases before and after each enhancement. Measure analyst time to identify missing evidence, additional collection rounds, agreement with reviewed chains and volumes, unresolved-link visibility and whether every result opens the correct source. Set pilot targets with the lead; do not claim savings or a percentage reduction in overlap before measurement.')
heading('Suggested explanation to the lead')
p('“Our current POC already grounds summaries in calculated evidence, but it still shares the broad investigation purpose of Daybreak Blue. I propose Evidence Readiness first: it checks whether our required logs, fields and time coverage are available and gives analysts a precise collection checklist. We can then add Export Reconstruction to connect sessions and jobs with reproducible rules and compare recorded volumes. AI explains these results. These enhancements give us a workflow tailored to our sources, while Blue could complement the analysis. Red targets authorized security testing, which remains outside our current scope.”')
heading('Sources and assessment basis')
a=p('[1] ');hyperlink(a,'OpenAI Daybreak','https://openai.com/daybreak/');a.add_run(' — official Blue and Red positioning. Checked 25 November 2026.')
a=p('[2] ');hyperlink(a,'OpenAI Daybreak access overview','https://help.openai.com/en/articles/20001258-openai-daybreak-trusted-access-for-cyber-overview');a.add_run(' — access tiers and supported workflow categories. Checked 25 November 2026.')
p('[3] POC repository: README.md; backend/app/parsing.py, grounding.py and models.py; frontend/src/types.ts and Workspace.tsx. Existing UI image: .ui-grounded-review.png. Current-state statements reflect these files; proposed screens show illustrative data.')
for a in doc.paragraphs[-3:]:
    a.paragraph_format.space_after=Pt(4)
    for r in a.runs:r.font.size=Pt(8.5)
doc.core_properties.title='Security Incident Investigation POC Enhancement Assessment'
doc.core_properties.subject='Evidence readiness and data export reconstruction with Daybreak comparison'
doc.core_properties.author='Security Incident Investigation POC team'
doc.save(OUT/'SIIA_POC_Enhancement_Proposal.docx')
print(OUT/'SIIA_POC_Enhancement_Proposal.docx')
