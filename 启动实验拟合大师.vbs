Option Explicit

Dim fso, shell, rootDir, mainPy, batchPath, exePath
Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")

rootDir = fso.GetParentFolderName(WScript.ScriptFullName)
mainPy = """" & fso.BuildPath(rootDir, "main.py") & """"
batchPath = """" & fso.BuildPath(rootDir, "启动实验拟合大师.bat") & """"
exePath = """" & fso.BuildPath(fso.BuildPath(rootDir, "dist"), "实验拟合大师.exe") & """"

shell.CurrentDirectory = rootDir

If fso.FileExists(fso.BuildPath(fso.BuildPath(rootDir, "dist"), "实验拟合大师.exe")) Then
    shell.Run exePath, 0, False
    WScript.Quit 0
End If

If LaunchWithResolvedPython("pythonw.exe", mainPy, rootDir, False) Then
    WScript.Quit 0
End If

If LaunchWithResolvedPython("python.exe", mainPy, rootDir, True) Then
    WScript.Quit 0
End If

shell.Run batchPath, 1, False

Function LaunchWithResolvedPython(fileName, scriptPath, workDir, visibleWindow)
    Dim resolved
    resolved = ResolvePythonPath(fileName)
    If resolved = "" Then
        LaunchWithResolvedPython = False
        Exit Function
    End If

    shell.Run """" & resolved & """ " & scriptPath, IIf(visibleWindow, 1, 0), False
    LaunchWithResolvedPython = True
End Function

Function ResolvePythonPath(fileName)
    Dim customPath
    customPath = ""

    If LCase(fileName) = "pythonw.exe" Then
        customPath = shell.ExpandEnvironmentStrings("%FITMASTER_PYTHONW%")
    ElseIf LCase(fileName) = "python.exe" Then
        customPath = shell.ExpandEnvironmentStrings("%FITMASTER_PYTHON%")
    End If

    If customPath <> "" And customPath <> "%" & UCase(Replace(fileName, ".", "")) & "%" Then
        If fso.FileExists(customPath) Then
            ResolvePythonPath = customPath
            Exit Function
        End If
    End If

    ResolvePythonPath = FindPythonUnderLocalAppData(fileName)
    If ResolvePythonPath <> "" Then
        Exit Function
    End If

    ResolvePythonPath = FindOnPath(fileName)
End Function

Function FindPythonUnderLocalAppData(fileName)
    Dim baseDir, baseFolder, subFolder, bestPath, bestName
    baseDir = shell.ExpandEnvironmentStrings("%LocalAppData%\Programs\Python")
    bestPath = ""
    bestName = ""

    If Not fso.FolderExists(baseDir) Then
        FindPythonUnderLocalAppData = ""
        Exit Function
    End If

    If fso.FileExists(fso.BuildPath(fso.BuildPath(baseDir, "Python311"), fileName)) Then
        FindPythonUnderLocalAppData = fso.BuildPath(fso.BuildPath(baseDir, "Python311"), fileName)
        Exit Function
    End If

    Set baseFolder = fso.GetFolder(baseDir)
    For Each subFolder In baseFolder.SubFolders
        If LCase(Left(subFolder.Name, 7)) = "python3" Then
            If fso.FileExists(fso.BuildPath(subFolder.Path, fileName)) Then
                If bestName = "" Or LCase(subFolder.Name) > LCase(bestName) Then
                    bestName = subFolder.Name
                    bestPath = fso.BuildPath(subFolder.Path, fileName)
                End If
            End If
        End If
    Next

    FindPythonUnderLocalAppData = bestPath
End Function

Function FindOnPath(fileName)
    Dim exec, result
    exec = "cmd /c where " & fileName & " 2>nul"
    result = shell.Exec(exec).StdOut.ReadAll
    result = Trim(result)

    If result = "" Then
        FindOnPath = ""
        Exit Function
    End If

    FindOnPath = Split(result, vbCrLf)(0)
End Function

Function IIf(condition, trueValue, falseValue)
    If condition Then
        IIf = trueValue
    Else
        IIf = falseValue
    End If
End Function
