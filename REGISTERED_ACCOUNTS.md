# Registered Accounts

> For this local class project, passwords are stored as BCrypt hashes and cannot be recovered from the database. The accounts below are example accounts created by the app. Their known demo password is `password123`.

| Username | Email | Password |
|---|---|---|
| `alice` | `alice@example.com` | `password123` |
| `bob` | `bob@example.com` | `password123` |
| `exampleuser` | `exampleuser@example.com` | `password123` |

## Other Registrations

Any account registered through `/api/register` or the registration form has a BCrypt-hashed password. Its plaintext password is not retained by the application and is therefore not listed here.

## Security

Do not add real passwords or reuse passwords from other accounts. This file is intended for local coursework demonstration only.
