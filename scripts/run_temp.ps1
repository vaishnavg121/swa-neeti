 = "C:\Users\gvnag\Documents\ChatGPT\Swa.Neeti\e2e_data"
 = Start-Process -FilePath "python" -ArgumentList "-m uvicorn app.main:app --port 8000" -WorkingDirectory "apps\api" -PassThru -WindowStyle Hidden
 = "3001"
 = Start-Process -FilePath "pnpm.cmd" -ArgumentList "start" -WorkingDirectory "apps\web" -PassThru -WindowStyle Hidden
Start-Sleep -Seconds 10
cd tests\e2e
npx playwright test --reporter=line
Stop-Process -Id .Id -Force
Stop-Process -Id .Id -Force
