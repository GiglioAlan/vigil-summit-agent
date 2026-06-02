import resend
from typing import Optional, Dict, Any
from ..config import settings


class EmailService:
    def __init__(self):
        if settings.resend_api_key:
            resend.api_key = settings.resend_api_key

    async def send(
        self,
        to: str,
        subject: str,
        body_text: str,
        body_html: Optional[str] = None,
        lead_id: Optional[str] = None,
        reply_to: Optional[str] = None
    ) -> Dict[str, Any]:
        if not settings.resend_api_key:
            # Mock mode for testing without API key
            print(f"[EMAIL MOCK] To: {to} | Subject: {subject}")
            print(f"[EMAIL MOCK] Body preview: {body_text[:200]}...")
            return {"id": f"mock_{lead_id}_{subject[:10]}", "mock": True}

        html_content = body_html or self._text_to_html(body_text)

        # Add tracking pixel if lead_id provided
        if lead_id and settings.frontend_base_url:
            tracking_pixel = (
                f'<img src="{settings.frontend_base_url}/api/track/open/{lead_id}" '
                f'width="1" height="1" style="display:none" />'
            )
            html_content = html_content + tracking_pixel

        params = {
            "from": settings.email_from,
            "to": [to],
            "subject": subject,
            "html": html_content,
            "text": body_text,
        }

        if reply_to or settings.email_reply_to:
            params["reply_to"] = reply_to or settings.email_reply_to

        try:
            result = resend.Emails.send(params)
            return {"id": result.get("id"), "success": True}
        except Exception as e:
            print(f"[EMAIL ERROR] {e}")
            return {"error": str(e), "success": False}

    def _text_to_html(self, text: str) -> str:
        """Converte texto simples em HTML básico."""
        html_body = text.replace("\n\n", "</p><p>").replace("\n", "<br/>")
        return f"""
        <!DOCTYPE html>
        <html>
        <head>
          <meta charset="utf-8">
          <style>
            body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
                   color: #1a1a2e; max-width: 600px; margin: 0 auto; padding: 20px; }}
            .header {{ background: linear-gradient(135deg, #0f3460, #16213e);
                       color: white; padding: 30px; border-radius: 8px 8px 0 0; text-align: center; }}
            .header h1 {{ margin: 0; font-size: 22px; }}
            .header p {{ margin: 5px 0 0; opacity: 0.8; font-size: 14px; }}
            .content {{ background: #f8f9fa; padding: 30px; border-radius: 0 0 8px 8px; }}
            .cta {{ display: inline-block; background: #e94560; color: white !important;
                    padding: 12px 30px; border-radius: 6px; text-decoration: none;
                    font-weight: bold; margin: 20px 0; }}
            .footer {{ text-align: center; color: #888; font-size: 12px; margin-top: 20px; }}
          </style>
        </head>
        <body>
          <div class="header">
            <h1>Vigil Summit</h1>
            <p>Segurança para a Era da IA</p>
          </div>
          <div class="content">
            <p>{html_body}</p>
          </div>
          <div class="footer">
            <p>Vigil.AI — Monitoramento Contínuo de Postura de Segurança</p>
            <p>São Paulo, Brasil</p>
          </div>
        </body>
        </html>
        """
