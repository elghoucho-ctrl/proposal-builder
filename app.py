"""RFP Proposal Builder — FastAPI backend."""

import os
import json
import re
import tempfile
import traceback

from dotenv import load_dotenv
from fastapi import FastAPI, Request, UploadFile, File, Form
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import google.generativeai as genai

load_dotenv()

app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# ---------------------------------------------------------------------------
# File extraction helpers
# ---------------------------------------------------------------------------

def extract_text_from_pdf(file_bytes: bytes) -> str:
    """Extract text from a PDF file using PyMuPDF."""
    import fitz
    text_parts = []
    with fitz.open(stream=file_bytes, filetype="pdf") as doc:
        for page in doc:
            text_parts.append(page.get_text())
    return "\n".join(text_parts)


def extract_text_from_docx(file_bytes: bytes) -> str:
    """Extract text from a DOCX file."""
    from docx import Document
    import io
    doc = Document(io.BytesIO(file_bytes))
    return "\n".join(para.text for para in doc.paragraphs if para.text.strip())


def extract_text_from_file(filename: str, file_bytes: bytes) -> str:
    """Extract text based on file extension."""
    ext = os.path.splitext(filename)[1].lower()
    if ext == ".pdf":
        return extract_text_from_pdf(file_bytes)
    elif ext in (".docx", ".doc"):
        return extract_text_from_docx(file_bytes)
    elif ext in (".txt", ".md", ".csv", ".rtf"):
        return file_bytes.decode("utf-8", errors="replace")
    else:
        # Try as plain text
        return file_bytes.decode("utf-8", errors="replace")


# ---------------------------------------------------------------------------
# Asimov context
# ---------------------------------------------------------------------------

ASIMOV_CONTEXT = """
ABOUT ASIMOV, INC.
- Synthetic & computational biology company, MIT spin-out (2017), headquartered in Boston, MA
- Raised >$200M, 100+ employees, 50+ biopharma partners, 70+ drug programs
- Three main offerings: CHO Edge (large biologics CLD), LV Edge (lentiviral vector CLD), AAV Edge (AAV gene therapy CLD)
- All platforms use proprietary transposase, Kernel software for codon optimization, and custom expression vectors

CHO EDGE SYSTEM:
- Cell line development for large biologics (mAbs, bispecifics, Fc fusions, enzymes)
- Key differentiator: computational models + synthetic biology to design a panel of unique expression vectors tailored to EACH molecule (minimum 8 vectors per program)
- Competitors typically use a single platform vector — Asimov customizes per molecule
- Proprietary codon optimization (Kernel software) and proprietary transposase for genomic integration
- Host cell lines: Asimov GS KO CHO (standard), Asimov CHO-K1 FUT8 KO (afucosylated)
- ~34 weeks for CLD service
- Also available as out-licensing for in-house CLD teams

LV EDGE SYSTEM:
- Stable cell line development for lentiviral vector production — replacing industry-standard transient transfection
- Host cell line: HEK293 suspension cells
- Two cell line types: Packaging Cell Line (viral packaging genes stably integrated, transfect GOI only) and Fully-Stable Producer Cell Line (ALL genes integrated, no transfection at manufacturing)
- Off-the-shelf VSV-G packaging cell line available
- ~31 weeks to RCB for CLD service
- Also available as out-licensing

AAV EDGE SYSTEM:
- Fully stable, inducible HEK293 cell line for therapeutic AAV production
- Built on Asimov's HEK293 2.0 cell line (suspension-adapted, chemically defined medium)
- Only fully-stable producer type (all genes integrated, just induce for production)
- ~32 weeks from sequence to RCB
- Stability evaluation up to 70 generations

NOTES:
- RFPs are received under a CDA (Confidential Disclosure Agreement), so proposals should include full pricing, fees, milestones, payment terms, and contract details when available from the uploaded documents
- Accurately carry over any pricing tables, fee schedules, and terms from the template or supplementary documents into the generated proposal
"""


# ---------------------------------------------------------------------------
# Gemini generation
# ---------------------------------------------------------------------------

def generate_proposal(
    rfp_text: str,
    template_text: str,
    qa_text: str,
    supplementary_texts: list[tuple[str, str]],
    offering: str,
    additional_instructions: str,
) -> dict:
    """Call Gemini to generate a tailored proposal from RFP and supporting docs."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY not set in environment")

    genai.configure(api_key=api_key)
    model = genai.GenerativeModel("gemini-3.1-pro-preview")

    # Build the prompt
    system_prompt = f"""You are an expert proposal writer for Asimov, Inc., a synthetic and computational biology company. Your job is to create compelling, professional, and technically accurate proposals in response to customer RFPs (Requests for Proposals).

{ASIMOV_CONTEXT}

YOUR TASK:
Analyze the customer's RFP and generate a tailored proposal that:
1. Directly addresses every requirement and question in the RFP
2. Follows the structure and tone of Asimov's standard proposal template (provided)
3. Incorporates answers from the Q&A document where relevant
4. Highlights Asimov's technical differentiators relevant to this customer's needs
5. Is professional, clear, and persuasive
6. Includes full pricing, fees, milestones, payment terms, and contract details as found in the template or supplementary documents — these proposals go to customers under CDA

FORMATTING:
- Use clear section headers
- Use bullet points for key capabilities and deliverables
- Include a professional executive summary at the top
- Match the structure of the provided template as closely as possible
- Where the RFP asks questions, address them directly and specifically
- If you don't have enough information to answer a specific RFP question, flag it with [ACTION NEEDED: ...]

EXPERT FEEDBACK:
After generating the proposal, provide expert-level feedback and suggestions. You are a seasoned proposal strategist who has deep knowledge of Asimov's capabilities. Your feedback should include:
- **Strengths**: What makes this proposal strong — what's likely to resonate with the customer
- **Suggested additions**: Asimov capabilities, data points, case studies, or differentiators from the context above that could strengthen the proposal but weren't in the uploaded documents (e.g. "Consider mentioning the 50+ biopharma partnerships to build credibility" or "The 8-vector panel approach is a major differentiator for this molecule type — consider expanding on it")
- **Gaps or risks**: Areas where the proposal may be weak, where the RFP asks for something not fully addressed, or where competitors might have an edge
- **Tone/positioning tips**: Suggestions on how to frame certain sections for maximum impact with this specific customer

OUTPUT FORMAT — return valid JSON only, no markdown fences:
{{"title": "proposal title", "sections": [{{"heading": "section heading", "content": "section content with markdown formatting"}}], "action_items": ["list of items that need Omar's attention or additional info"], "expert_feedback": [{{"category": "Strengths|Suggested Addition|Gap/Risk|Positioning Tip", "feedback": "the specific feedback"}}]}}
"""

    user_parts = []

    user_parts.append("=== CUSTOMER RFP ===\n" + (rfp_text or "[No RFP document provided]"))

    if template_text:
        user_parts.append("\n\n=== ASIMOV STANDARD PROPOSAL TEMPLATE ===\n" + template_text)

    if qa_text:
        user_parts.append("\n\n=== Q&A ANSWERS DOCUMENT ===\n" + qa_text)

    for name, text in supplementary_texts:
        user_parts.append(f"\n\n=== SUPPLEMENTARY DOCUMENT: {name} ===\n" + text)

    if offering and offering != "auto":
        user_parts.append(f"\n\n=== OFFERING FOCUS ===\nFocus this proposal on the {offering.replace('_', ' ').upper()} system.")

    if additional_instructions:
        user_parts.append(f"\n\n=== ADDITIONAL INSTRUCTIONS FROM OMAR ===\n{additional_instructions}")

    user_parts.append("\n\nGenerate the tailored proposal now. Return ONLY the JSON object.")

    user_prompt = "\n".join(user_parts)

    response = model.generate_content(
        [{"role": "user", "parts": [system_prompt + "\n\n" + user_prompt]}],
        generation_config=genai.types.GenerationConfig(
            temperature=0.5,
            max_output_tokens=65536,
        ),
    )

    # Extract text — handle thinking models
    text = ""
    try:
        text = response.text.strip()
    except ValueError:
        for candidate in response.candidates:
            for part in candidate.content.parts:
                if hasattr(part, "thought") and part.thought:
                    continue
                if hasattr(part, "text") and part.text:
                    text += part.text
        text = text.strip()

    print(f"[DEBUG] Raw Gemini response (first 2000 chars):\n{text[:2000]}")

    if not text:
        raise ValueError("Gemini returned an empty response")

    # Strip markdown code fences if present
    fence_match = re.search(r"```(?:json)?\s*\n?(.*?)```", text, re.DOTALL)
    if fence_match:
        text = fence_match.group(1).strip()

    # Extract JSON object
    json_match = re.search(r"\{.*\}", text, re.DOTALL)
    if json_match:
        text = json_match.group(0)

    print(f"[DEBUG] Parsed JSON (first 1000 chars):\n{text[:1000]}")

    result = json.loads(text)

    if "sections" not in result:
        raise ValueError(f"Missing 'sections' in response: {text[:200]}")

    return result


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.post("/generate")
async def generate(
    rfp: UploadFile = File(None),
    template: UploadFile = File(None),
    qa: UploadFile = File(None),
    supplementary: list[UploadFile] = File(None),
    offering: str = Form("auto"),
    additional_instructions: str = Form(""),
):
    try:
        # Extract text from uploaded files
        rfp_text = ""
        if rfp and rfp.filename:
            rfp_bytes = await rfp.read()
            rfp_text = extract_text_from_file(rfp.filename, rfp_bytes)
            print(f"[DEBUG] RFP extracted: {len(rfp_text)} chars from {rfp.filename}")

        template_text = ""
        if template and template.filename:
            template_bytes = await template.read()
            template_text = extract_text_from_file(template.filename, template_bytes)
            print(f"[DEBUG] Template extracted: {len(template_text)} chars from {template.filename}")

        qa_text = ""
        if qa and qa.filename:
            qa_bytes = await qa.read()
            qa_text = extract_text_from_file(qa.filename, qa_bytes)
            print(f"[DEBUG] Q&A extracted: {len(qa_text)} chars from {qa.filename}")

        supplementary_texts = []
        if supplementary:
            for sup_file in supplementary:
                if sup_file and sup_file.filename:
                    sup_bytes = await sup_file.read()
                    sup_text = extract_text_from_file(sup_file.filename, sup_bytes)
                    supplementary_texts.append((sup_file.filename, sup_text))
                    print(f"[DEBUG] Supplementary extracted: {len(sup_text)} chars from {sup_file.filename}")

        if not rfp_text:
            return JSONResponse(
                {"error": "Please upload an RFP document."}, status_code=400
            )

        # Generate the proposal
        result = generate_proposal(
            rfp_text=rfp_text,
            template_text=template_text,
            qa_text=qa_text,
            supplementary_texts=supplementary_texts,
            offering=offering,
            additional_instructions=additional_instructions.strip(),
        )

        return JSONResponse(result)

    except json.JSONDecodeError as e:
        traceback.print_exc()
        return JSONResponse(
            {"error": f"Failed to parse AI response: {e}. Check terminal for debug output."},
            status_code=500,
        )
    except Exception as e:
        traceback.print_exc()
        return JSONResponse({"error": str(e)}, status_code=500)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
