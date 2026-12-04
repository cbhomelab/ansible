# Answers :8080 with 503 while llama-swap is intentionally down (iRacing open), so clients fail over instantly.
# Windows Firewall silently drops SYNs to closed ports, which would otherwise make clients wait out their full timeout.
$l = New-Object System.Net.HttpListener
$l.Prefixes.Add('http://+:8080/')
$l.Start()
while ($l.IsListening) {
  $c = $l.GetContext()
  $b = [Text.Encoding]::UTF8.GetBytes('{"error":"llama-swap paused while iRacing is running"}')
  $c.Response.StatusCode = 503
  $c.Response.ContentType = 'application/json'
  $c.Response.OutputStream.Write($b, 0, $b.Length)
  $c.Response.Close()
}
