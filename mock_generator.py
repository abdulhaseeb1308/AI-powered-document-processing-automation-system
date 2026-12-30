import os
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor

def draw_signature(c, x, y, name):
    """Draws a handwritten-style squiggly signature and printed name."""
    c.saveState()
    
    # Draw signature line
    c.setStrokeColor(HexColor("#1e293b"))
    c.setLineWidth(1.5)
    
    # Generate a realistic-looking cursive squiggle using bezier curves
    p = c.beginPath()
    p.moveTo(x, y + 10)
    p.curveTo(x + 15, y + 35, x + 25, y - 15, x + 45, y + 20)
    p.curveTo(x + 55, y + 30, x + 65, y - 10, x + 85, y + 15)
    p.curveTo(x + 95, y + 25, x + 105, y - 5, x + 120, y + 12)
    p.curveTo(x + 130, y + 25, x + 140, y + 5, x + 155, y + 10)
    # Add a horizontal flourish underlining or slash
    p.moveTo(x - 5, y + 5)
    p.curveTo(x + 50, y - 5, x + 100, y + 15, x + 160, y + 2)
    
    c.drawPath(p, fill=0, stroke=1)
    
    # Draw the printed name underneath
    c.setFont("Helvetica-Bold", 10)
    c.setFillColor(HexColor("#334155"))
    c.drawString(x, y - 15, f"Name: {name}")
    
    c.restoreState()

def draw_stamp(c, x, y, text_line1, text_line2):
    """Draws a colored circular company stamp/seal."""
    c.saveState()
    
    # Draw outer circle (double borders)
    c.setStrokeColor(HexColor("#b91c1c"))  # stamp red
    c.setLineWidth(2)
    c.circle(x, y, 40, stroke=1, fill=0)
    c.setLineWidth(0.8)
    c.circle(x, y, 37, stroke=1, fill=0)
    
    # Draw center text
    c.setFont("Helvetica-Bold", 8)
    c.setFillColor(HexColor("#b91c1c"))
    c.drawCentredString(x, y + 8, text_line1.upper())
    c.drawCentredString(x, y - 8, text_line2.upper())
    
    # Draw some divider lines in the stamp
    c.setLineWidth(0.5)
    c.line(x - 30, y, x + 30, y)
    
    c.restoreState()

def draw_logo(c, x, y, width, height, text):
    """Draws a corporate logo badge."""
    c.saveState()
    # Draw colored background
    c.setFillColor(HexColor("#1e3a8a"))  # Deep Blue
    c.roundRect(x, y, width, height, 4, fill=1, stroke=0)
    
    # Draw logo icon (simple diamond)
    c.setFillColor(HexColor("#60a5fa"))  # Light Blue
    p = c.beginPath()
    p.moveTo(x + 10, y + height/2)
    p.lineTo(x + 20, y + height - 10)
    p.lineTo(x + 30, y + height/2)
    p.lineTo(x + 20, y + 10)
    p.close()
    c.drawPath(p, fill=1, stroke=0)
    
    # Draw text
    c.setFont("Helvetica-Bold", 12)
    c.setFillColor(HexColor("#ffffff"))
    c.drawString(x + 40, y + height/2 - 4, text)
    
    c.restoreState()

def generate_mock_poa(output_path="mock_power_of_attorney.pdf"):
    c = canvas.Canvas(output_path, pagesize=letter)
    width, height = letter
    
    # ==================== PAGE 1 ====================
    # Logo
    draw_logo(c, 50, height - 80, 200, 40, "GLOBAL LOGISTICS INC.")
    
    # Title
    c.setFont("Helvetica-Bold", 18)
    c.setFillColor(HexColor("#0f172a"))
    c.drawCentredString(width/2, height - 130, "GENERAL POWER OF ATTORNEY")
    
    # Divider line
    c.setStrokeColor(HexColor("#cbd5e1"))
    c.setLineWidth(1)
    c.line(50, height - 150, width - 50, height - 150)
    
    # Body Text
    text_lines = [
        "This General Power of Attorney is made and executed on this 27th day of August, 2026, by and",
        "between the granting party and the appointed attorneys-in-fact as detailed below:",
        "",
        "GRANTING COMPANY (PRINCIPAL):",
        "GLOBAL LOGISTICS INC., a corporation organized and existing under the laws of Delaware,",
        "having its principal executive offices at 500 Enterprise Way, Wilmington, Delaware.",
        "",
        "GRANTOR (PERSON GIVING POWER):",
        "I, JOHNATHAN DOE, acting in my official capacity as President and Chief Executive Officer of",
        "GLOBAL LOGISTICS INC. (hereinafter referred to as the 'Principal'), do hereby constitute and",
        "appoint the following receiving parties as my true and lawful Attorneys-in-Fact:",
        "",
        "RECEIVING PERSONS (GRANTEES / ATTORNEYS-IN-FACT):",
        "1. JANE SMITH, Vice President of Operations, residing at 456 Agent Boulevard, New York, NY.",
        "2. ROBERT JOHNSON, Chief Financial Officer, residing at 789 Finance Street, Boston, MA.",
        "",
        "The Principal hereby grants to the Attorneys-in-Fact full power and authority to act jointly or",
        "severally in the name of the Principal to execute documents, enter into contracts, and manage",
        "all administrative and business operations of the company."
    ]
    
    y = height - 180
    c.setFont("Helvetica", 11)
    c.setFillColor(HexColor("#1e293b"))
    for line in text_lines:
        if line.endswith(":"):
            c.setFont("Helvetica-Bold", 11)
            c.setFillColor(HexColor("#0f172a"))
            c.drawString(50, y, line)
            c.setFont("Helvetica", 11)
            c.setFillColor(HexColor("#1e293b"))
        else:
            c.drawString(50, y, line)
        y -= 20
    
    # Stamp on page 1
    draw_stamp(c, width - 120, 200, "GLOBAL LOGISTICS", "SEAL 2026")
    
    # Page number
    c.setFont("Helvetica", 9)
    c.setFillColor(HexColor("#64748b"))
    c.drawCentredString(width/2, 40, "Page 1 of 2")
    
    c.showPage()
    
    # ==================== PAGE 2 ====================
    # Title
    c.setFont("Helvetica-Bold", 14)
    c.setFillColor(HexColor("#0f172a"))
    c.drawString(50, height - 80, "Execution and Signatures")
    c.line(50, height - 90, width - 50, height - 90)
    
    text_lines_p2 = [
        "IN WITNESS WHEREOF, the Principal has signed and sealed this Power of Attorney on the date",
        "first written above. This instrument shall remain in full force and effect until revoked in writing",
        "by the Principal.",
        "",
        "Signed, sealed, and delivered in the presence of the parties below:"
    ]
    
    y = height - 120
    c.setFont("Helvetica", 11)
    c.setFillColor(HexColor("#1e293b"))
    for line in text_lines_p2:
        c.drawString(50, y, line)
        y -= 20
        
    # Signatures layout
    # Grantor signature
    draw_signature(c, 100, y - 100, "JOHNATHAN DOE (Grantor)")
    
    # Grantee 1 signature
    draw_signature(c, 380, y - 100, "JANE SMITH (Grantee)")
    
    # Grantee 2 signature
    draw_signature(c, 100, y - 250, "ROBERT JOHNSON (Grantee)")
    
    # Company stamp on page 2
    draw_stamp(c, 440, y - 220, "GLOBAL LOGISTICS", "OFFICIAL STAMP")
    
    # Page number
    c.setFont("Helvetica", 9)
    c.setFillColor(HexColor("#64748b"))
    c.drawCentredString(width/2, 40, "Page 2 of 2")
    
    c.showPage()
    c.save()
    print(f"Mock POA PDF successfully generated at: {output_path}")

if __name__ == "__main__":
    generate_mock_poa()
