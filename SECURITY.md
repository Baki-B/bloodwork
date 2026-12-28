# Security

Please report a security problem [in private](https://github.com/Baki-B/bloodwork/security/advisories/new) and not in an issue.
You will get an answer within a week. Fixes go into the newest version.

What matters most here:

- **Data must stay where it is.** The package opens no network connection. The page fetches Python and pandas from public
  servers, and its content security policy lets it talk to nobody else. Anything that gets around this is a security problem.
- **A file must not be able to run anything.** Files are parsed, never executed. A repair script is text until you run it. If a
  column name or a value can smuggle code into a report or a script, that is a security problem.
