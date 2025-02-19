import json_log_formatter
import json

class CustomJsonFormatterFluentdLogging(json_log_formatter.JSONFormatter):
    def determine_logging_type(self, record, extra):
        extra["@target_index"] = "astrokure_backend_server"
        print('record.name: ', record.name)
        if record.name == "frontend_logging_middleware":
            extra["@target_index"] = "astrokure_frontend_server_new"

        print('extra: ', extra)
        return extra

    def json_record(self, message, extra, record):
        xdata = json.loads(message)
        extra['level'] = record.levelname
        extra['traceback_info'] = ""
        extra['exception_class'] = ""
        extra['execption_info'] = ""
        
        if xdata.get("status_code") in [500, "500"]:
            extra['traceback_info'] = xdata["response_body"]["traceback_info"]
            extra['exception_class'] = xdata["response_body"]["exception_class"]
            extra['execption_info'] = xdata["response_body"]["execption_info"]
            extra['level'] = "ERROR"
            xdata["response_body"] = "---- {} ----"
            xdata['start_time'] = ""
            xdata['end_time'] = ""
            xdata['duration_milliseconds'] = ""
        elif xdata.get("status_code") in [404, "404"]:
            xdata["response_body"] = "---- {} ----"
        else:
            xdata["response_body"] = f"---- {xdata['response_body']} ----"
        
        extra['taskName'] = record.name
        extra['message'] = xdata

        extra = self.determine_logging_type(record, extra)
        print('extra: ', extra)
        
        return extra
    
    def format(self, record):
        data = super().format(record)
        # convert stringified JSON to JSON UTF-8 compatible.
        data = self.json_to_utf8(data)

        # convert stringified JSON to actual JSON data format.
        data = json.loads(data)
        print('data: ', data)
        return data

    def json_to_utf8(self, data):
        try:
            data = json.loads(data)
            return json.dumps(data, ensure_ascii=False, default=str).encode('utf-8')
        except Exception as e:
            print(f"Error converting to UTF-8: {e}")
            return data


class CustomJsonFormatterFileLogging(json_log_formatter.JSONFormatter):

    def determine_logging_type(self, record, extra):
        extra["@target_index"] = "astrokure_backend_server"
        if record.name == "frontend_logging_middleware":
            extra["@target_index"] = "astrokure_frontend_server_new"

        return extra
    
    def json_record(self, message, extra, record):
        xdata = json.loads(message)
        extra['level'] = record.levelname
        extra['traceback_info'] = ""
        extra['exception_class'] = ""
        extra['execption_info'] = ""

        if xdata.get("status_code") in [500, "500"]:
            extra['traceback_info'] = xdata["response_body"]["traceback_info"]
            extra['exception_class'] = xdata["response_body"]["exception_class"]
            extra['execption_info'] = xdata["response_body"]["execption_info"]
            extra['level'] = "ERROR"
            xdata["response_body"] = {}
            xdata['start_time'] = ""
            xdata['end_time'] = ""
            xdata['duration_milliseconds'] = ""
        
        extra['taskName'] = record.name
        extra['message'] = xdata

        extra = self.determine_logging_type(record, extra)
        return extra
    
    def format(self, record):
        data = super().format(record)
        return data

