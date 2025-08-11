from django.utils.translation import gettext as _
from django.core.mail import send_mail, BadHeaderError, EmailMessage
import traceback
from django.conf import settings


class EmailServiceManager:
    """
    A class to manage sending emails using Django's send_mail function.

    Attributes:
    - from_email (str): The sender's email address. Defaults to settings.DEFAULT_FROM_EMAIL.
    """

    def __init__(self, from_email=None):
        """
        Initialize the EmailServiceManager with the sender's email address.

        Args:
        - from_email (str, optional): The sender's email address. Defaults to settings.DEFAULT_FROM_EMAIL.
        """
        self.from_email = from_email or settings.DEFAULT_FROM_EMAIL
        
        # Validate the sender's email address
        if not self.from_email or '@' not in self.from_email:
            raise ValueError("Invalid from_email address")

    def dispatch_email(self, subject, recipient_list, message=None, html_message=None):
        """
        Send an email using Django's send_mail function.

        Args:
        - subject (str): The subject of the email.
        - recipient_list (list): A list of recipient email addresses.
        - message (str, optional): The plain text message of the email. Defaults to None.
        - html_message (str, optional): The HTML message of the email. Defaults to None.

        Returns:
        - tuple: A tuple containing a boolean indicating success or failure, and a message string.
        """
        try:
            for recipient in recipient_list:
                if not recipient or '@' not in recipient:
                    raise ValueError("Invalid recipient email address")

            send_mail(
                subject=subject,
                message=message,
                from_email=self.from_email,
                recipient_list=recipient_list,
                html_message=html_message,
                fail_silently=False,
            )

        except BadHeaderError:
            return False, _('Invalid header found.')
        except Exception as e:
            # Handle other exceptions like network errors
            traceback.print_exc()  # Print traceback for debugging
            return False, _(f'Error: {str(e)}')
        return True, _('Email sent successfully.')

    def send_feedback_email(self, user_details, feedback_data, attachments=None):
        subject = "User Feedback Received"
        recipient_list = [email.strip() for email in settings.FEEDBACK_EMAILS.split(',')]

        message_body = f"""
        Dear CEO,

        A new user feedback has been submitted with the following details:

        User ID: {user_details.get('user_id', 'N/A')}
        User Name: {user_details.get('user_name', 'N/A')}
        Contact Number: {user_details.get('mobile_number', 'N/A')}
        Email: {user_details.get('email', 'N/A')}

        Suggestion:
        {feedback_data.get('feedback_text_1', '')}

        Feedback:
        {feedback_data.get('feedback_text_2', '')}

        """

        try:
            email = EmailMessage(
                subject=subject,
                body=message_body,
                from_email=self.from_email,
                to=recipient_list,
            )

            if attachments:
                for filename, file_content in attachments.items():
                    # file_content is raw binary data
                    email.attach(filename, file_content)

            email.send(fail_silently=False)
            return True, _('Feedback email sent successfully.')
        except BadHeaderError:
            return False, _('Invalid header found for feedback email.')
        except Exception as e:
            traceback.print_exc()
            return False, _(f'Error sending feedback email: {str(e)}')
