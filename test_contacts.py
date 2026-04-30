from mcp_server import authenticate_google, search_contacts
res = search_contacts("Akshay")
with open("error.txt", "w") as f:
    f.write(str(res))
