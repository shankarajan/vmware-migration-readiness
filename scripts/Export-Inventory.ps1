<#
.SYNOPSIS
Exports the inventory columns that the readiness checker reads. Read-only.

.DESCRIPTION
Connect with Connect-VIServer first, using an account that has only the
Read-only role. The application and owner columns come from vSphere tags in
the categories you name.

.EXAMPLE
./Export-Inventory.ps1 -Path inventory.csv
#>
[CmdletBinding()]
param(
    [string]$Path = 'inventory.csv',
    [string]$ApplicationCategory = 'Application',
    [string]$OwnerCategory = 'Owner'
)

$ErrorActionPreference = 'Stop'

$rows = foreach ($vm in Get-VM) {
    $config = $vm.ExtensionData.Config
    $devices = $config.Hardware.Device
    $disks = @(Get-HardDisk -VM $vm)
    $tags = @(Get-TagAssignment -Entity $vm)
    $tag = {
        param($category)
        ($tags | Where-Object { $_.Tag.Category.Name -eq $category } |
            Select-Object -First 1).Tag.Name
    }
    $sharedBus = @($devices | Where-Object {
        $_ -is [VMware.Vim.VirtualSCSIController] -and $_.SharedBus -ne 'noSharing'
    }).Count -gt 0
    $multiWriter = @($devices | Where-Object {
        $_ -is [VMware.Vim.VirtualDisk] -and $_.Backing.Sharing -eq 'sharingMultiWriter'
    }).Count -gt 0

    [pscustomobject]@{
        name               = $vm.Name
        application        = & $tag $ApplicationCategory
        owner              = & $tag $OwnerCategory
        guest_os           = $config.GuestFullName
        firmware           = $config.Firmware
        disk_gb            = [math]::Round(($disks | Measure-Object CapacityGB -Sum).Sum).ToString([cultureinfo]::InvariantCulture)
        snapshots          = @(Get-Snapshot -VM $vm).Count
        raw_device_mapping = @($disks | Where-Object DiskType -like 'Raw*').Count -gt 0
        shared_disk        = $sharedBus -or $multiWriter
        passthrough_device = @($devices | Where-Object { $_ -is [VMware.Vim.VirtualPCIPassthrough] }).Count -gt 0
        virtual_tpm        = @($devices | Where-Object { $_ -is [VMware.Vim.VirtualTPM] }).Count -gt 0
    }
}

$rows | Export-Csv -Path $Path -NoTypeInformation -Encoding utf8
Write-Output "Exported $(@($rows).Count) virtual machines to $Path"
