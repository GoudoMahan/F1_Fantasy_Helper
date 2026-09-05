[CmdletBinding(SupportsShouldProcess = $true, ConfirmImpact = "Low")]
param(
    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$Message
)

$ErrorActionPreference = "Stop"
$applicationName = "F1 Fantasy Helper"

if (-not $PSCmdlet.ShouldProcess($applicationName, "display a season-cycle failure notification")) {
    return
}

try {
    [void][Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime]
    [void][Windows.UI.Notifications.ToastTemplateType, Windows.UI.Notifications, ContentType = WindowsRuntime]

    $toastXml = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent(
        [Windows.UI.Notifications.ToastTemplateType]::ToastText02
    )
    $textNodes = $toastXml.GetElementsByTagName("text")
    [void]$textNodes.Item(0).AppendChild($toastXml.CreateTextNode("Season cycle failed"))
    [void]$textNodes.Item(1).AppendChild($toastXml.CreateTextNode($Message))

    $notification = [Windows.UI.Notifications.ToastNotification]::new($toastXml)
    [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($applicationName).Show($notification)
}
catch {
    throw "Could not display the F1 Fantasy Helper failure notification: $($_.Exception.Message)"
}
