import os
import textwrap
from datetime import datetime  # Imported datetime
from jinja2 import Template
from weasyprint import HTML, CSS
from weasyprint.text.fonts import FontConfiguration

# --- 1. WINDOWS GTK3 FIX ---
gtk_location = r"C:\Program Files\GTK3-Runtime Win64\bin"
if os.name == 'nt' and os.path.exists(gtk_location):
    os.add_dll_directory(gtk_location)

def generate_notesheet_pdf():
    # --- 2. CHECK FONT ---
    font_filename = "NotoSansDevanagari-Regular.ttf"
    if not os.path.exists(font_filename):
        print(f"❌ Error: '{font_filename}' not found! Please copy it to this folder.")
        return

    font_path = os.path.abspath(font_filename).replace('\\', '/')

    # --- 3. DATA (With Date Added) ---
    body_text = """
    उपरोक्त विषयांतर्गत आवेदक द्वारा प्रस्तुत आवेदन पत्र का अवलोकन किया गया। आवेदक ने संस्थान में 5 वर्ष से अधिक कार्य किया है, अतः वे ग्रेच्युटी भुगतान अधिनियम 1972 के तहत पात्रता रखते हैं।

    नियोक्ता (Employer) को पूर्व में नोटिस जारी किया गया था, जिसका उन्होंने अभी तक कोई संतोषजनक उत्तर नहीं दिया है।

    अतः प्रकरण की आगामी सुनवाई हेतु पक्षकारों को अंतिम अवसर प्रदान करना उचित होगा।
    """

    context = {
        "office_header_title": "कार्यालय नियंत्रक, भुगतान ऑफ ग्रेच्युटी एक्ट 1972",
        "office_header_subtitle": "श्रम विभाग, इंदौर संभाग (म.प्र.)",
        
        # --- NEW: DATE FIELD ADDED HERE ---
        "current_date": datetime.now().strftime("%d-%m-%Y"),
        
        "applicant_name": "श्री रामेश्वर प्रसाद S/o श्री दीनदयाल",
        "applicant_address": "123, नंदा नगर, इंदौर (म.प्र.)",
        "applicant_mobile": "9876543210",
        "respondent_designation": "प्रबंधक (Manager)",
        "respondent_office": "मेसर्स विजय कंस्ट्रक्शन प्रा. लि., देवास नाका, इंदौर",
        "case_number": "LCMS/2025/899",
        "complaint_subject": "ग्रेच्युटी भुगतान में देरी के संबंध में",
        "complaint_body": textwrap.dedent(body_text),
        "prepared_by_name": "अमित कुमार (सहायक ग्रेड-3)",
        "signing_authority_name": "राजेश शर्मा",
        "signing_authority_designation": "नियंत्रक प्राधिकारी"
    }

    # --- 4. HTML TEMPLATE (Date Added in Layout) ---
    html_template = """
    <!doctype html>
    <html lang="hi">
    <head>
      <meta charset="utf-8" />
      <title>Note Sheet</title>
      <style>
        @font-face {
            font-family: 'HindiFont';
            src: url('file://{{ font_path }}');
        }

        @page {
            size: A4;
            margin: 25mm 20mm;
        }

        body {
            font-family: 'HindiFont', sans-serif;
            color: #000;
            font-size: 14px;
            line-height: 1.6;
        }

        .header { text-align: center; font-weight: bold; font-size: 16px; margin-bottom: 5px; }
        .subtitle { text-align: center; font-weight: bold; font-size: 14px; text-decoration: underline; margin-bottom: 30px; }

        /* Layout Table */
        table.layout { width: 100%; margin-bottom: 20px; border: none; border-collapse: collapse; }
        table.layout td { border: none; vertical-align: top; padding: 5px; }

        .label { font-weight: bold; }
        .subject { margin: 20px 0; font-weight: bold; text-align: center; text-decoration: underline; }
        
        .body-text { 
            text-align: justify; 
            margin-bottom: 40px;
        }

        .footer-table { width: 100%; margin-top: 50px; border: none; }
        .footer-table td { border: none; vertical-align: bottom; }
      </style>
    </head>
    <body>

        <div class="header">
            {{ office_header_title | default('कार्यालय नियंत्रक, भुगतान ऑफ ग्रेच्युटी एक्ट 1972') }}
        </div>
        
        {% if office_header_subtitle %}
        <div class="subtitle">
            {{ office_header_subtitle }}
        </div>
        {% endif %}

        <table class="layout">
            <tr>
                <td style="text-align: left; width: 50%;">
                    {% if applicant_name %}
                    <span class="label">आवेदक के नाम:</span> {{ applicant_name }}<br/>
                    {% endif %}
                    {% if applicant_address %}
                    <span class="label">निवासी:</span> {{ applicant_address }}<br/>
                    {% endif %}
                    {% if applicant_mobile %}
                    <span class="label">मो.</span> {{ applicant_mobile }}
                    {% endif %}
                </td>

                <td style="text-align: right; width: 50%;">
                    
                    <div style="margin-bottom: 10px;">
                        <span class="label">दिनांक:</span> {{ current_date }}
                    </div>

                    {% if respondent_designation %}
                    {{ respondent_designation }}<br/>
                    {% endif %}
                    {% if respondent_office %}
                    {{ respondent_office }}<br/><br/>
                    {% endif %}
                    {% if case_number %}
                    <span class="label">प्रकरण क्रमांक:</span> {{ case_number }}
                    {% endif %}
                </td>
            </tr>
        </table>

        <div class="subject">
            {% if complaint_subject %} विषय: {{ complaint_subject }} {% else %} विषय: - {% endif %}
        </div>

        <div class="body-text">
            {% if complaint_body %}
                {{ complaint_body | replace('\n', '<br/>') }}
            {% else %}
                आवेदक/आवेदिका द्वारा प्रस्तुत आवेदन पत्र उपर्युक्त ग्रेच्युटी प्राप्त करने हेतु प्रेषित किया गया है।
            {% endif %}
        </div>

        <table class="footer-table">
            <tr>
                <td style="text-align: left; width: 50%;">
                    {% if prepared_by_name %}
                    प्रस्तुतकर्ता: {{ prepared_by_name }}
                    {% endif %}
                </td>
                <td style="text-align: right; width: 50%;">
                    {% if signing_authority_name %}
                    <strong>{{ signing_authority_name }}</strong><br/>
                    {% endif %}
                    {% if signing_authority_designation %}
                    {{ signing_authority_designation }}
                    {% endif %}
                </td>
            </tr>
        </table>

    </body>
    </html>
    """

    # --- 5. RENDER & SAVE ---
    print("Generating PDF with Date...")
    template = Template(html_template)
    rendered_html = template.render(
        font_path=font_path,
        **context
    )

    font_config = FontConfiguration()
    output_filename = "Fixed_NoteSheet_With_Date.pdf"
    
    HTML(string=rendered_html, base_url=os.getcwd()).write_pdf(
        output_filename,
        font_config=font_config
    )
    
    print(f"✅ Success! Created: {output_filename}")

if __name__ == "__main__":
    generate_notesheet_pdf()