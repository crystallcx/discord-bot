serial_number = '123-345-283'
parsed_serial_number = serial_number.replace('-', '/', 1).replace('-', '.', 1)
print(parsed_serial_number)