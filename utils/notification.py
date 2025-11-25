class Notifier:
    @staticmethod
    def log_failure(context, message, slack_webhook=None):
        """
        Log failures and optionally send to Slack.
        """
        log_message = f"FAILURE CONTEXT: {context}\nMESSAGE: {message}"
        print(log_message)
        if slack_webhook:
            Notifier.send_slack(slack_webhook, log_message)
