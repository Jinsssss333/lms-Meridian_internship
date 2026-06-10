import csv
import io

def get_val(row_dict, possible_keys):
    for k, v in row_dict.items():
        if k and str(k).strip().lower() in possible_keys:
            return str(v).strip() if v else ""
    return ""

def test_parser(content_bytes):
    text_content = content_bytes.decode("utf-8-sig", errors="replace")
    text_content = text_content.replace("\r\n", "\n").replace("\r", "\n")

    if not text_content.strip():
        print("Empty file")
        return

    delimiter = ","
    first_line = text_content.split("\n")[0]
    if first_line.count(";") > first_line.count(","):
        delimiter = ";"
    elif first_line.count("\t") > first_line.count(","):
        delimiter = "\t"

    reader = csv.DictReader(io.StringIO(text_content), delimiter=delimiter)

    imported = 0
    errors = []
    row_idx = 1

    for row in reader:
        row_idx += 1
        if not any(row.values()):
            continue

        contact_person = get_val(row, ["contact_person", "contact person", "name", "person", "contact"])
        mobile = get_val(row, ["mobile", "mobile number", "phone", "phone number", "contact number"])

        if not contact_person or not mobile:
            errors.append(f"Row {row_idx}: 'Contact Person' and 'Mobile' are required. Found keys: {list(row.keys())}. Row: {row}")
            continue

        imported += 1

    print(f"Imported: {imported}")
    print(f"Errors: {errors}")

# Test 1: The exact template
template_str = "contact_person,company_name,mobile,whatsapp,email,lead_priority,lead_status,city,state\nJohn Doe,Acme Corp,9876543210,9876543210,john@acme.com,High,Open,Mumbai,Maharashtra\n"
print("Testing Template:")
test_parser(template_str.encode("utf-8"))

# Test 2: Semicolon delimiter
template_semi = template_str.replace(",", ";")
print("\nTesting Semicolon:")
test_parser(template_semi.encode("utf-8"))

# Test 3: Mac newlines
template_mac = template_str.replace("\n", "\r")
print("\nTesting Mac Newlines:")
test_parser(template_mac.encode("utf-8"))

# Test 4: UTF-16 Excel export
print("\nTesting UTF-16 Excel export:")
test_parser(template_str.encode("utf-16"))
