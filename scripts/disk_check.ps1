$d = Get-PSDrive C
"UsedGB={0:N1}" -f ($d.Used / 1GB)
"FreeGB={0:N2}" -f ($d.Free / 1GB)
