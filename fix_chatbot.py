# Fix unreachable code in chatbot.py
with open('apps/chatbot.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Find the return statement
return_pos = content.find("    return response\n\ndef get_target_for_period")
if return_pos > 0:
    # Keep everything up to and including the return statement
    keep_part = content[:return_pos + len("    return response\n")]
    # Find the ACTUAL get_target_for_period function
    real_func_pos = content.find("\ndef get_target_for_period(engine, target_type, target_year, target_month=None, target_week=None, project_id=None):")
    if real_func_pos > 0:
        rest = content[real_func_pos:]
        fixed_content = keep_part + rest
        with open('apps/chatbot.py', 'w', encoding='utf-8') as f:
            f.write(fixed_content)
        print("File cleaned successfully")
    else:
        print("Could not find real get_target_for_period")
else:
    print("Could not find return statement")
