#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
STM32F103 标准库 Keil 工程配置脚本
=====================================
在新建的工程文件夹内运行(无需先在 Keil 手动建工程):
进入文件夹, 右键打开终端/Git Bash, 输入配置指令, 脚本完成全部初始化。

工作方式:
  - 目录里有 .uvprojx → 在**原有工程基础上添加**标准库内容(保留工程名与用户改动)
  - 目录里没有 .uvprojx → 自动生成完整的 .uvprojx + .uvoptx, 一步到位

添加内容:
  - 代码: 补齐 library/start/user/system/hardware 缺失文件(已有文件不覆盖)
  - 工程文件: 缺失时自动生成, 并添加源文件组(start/library/system/user/hardware) + Define + IncludePath + ST-Link 调试器
  - 结构目录: Objects/Listings/DebugConfig

用法(在新建的工程目录内运行):
    new_project                                          # 芯片默认 STM32F103C8(有工程文件则自动读取 Device)
    new_project --device STM32F103C4T6                   # 或手动指定
    new_project --hex                                    # 开启 HEX 输出
    new_project clean                                    # 清当前目录编译产物(保留目录结构)

选项:
    --device 型号   芯片型号(用于选启动文件), 默认读工程文件里的 <Device>, 无工程文件时默认 STM32F103C8
    --density ld|md|hd|xl   强制密度(ld=小容量 md=中容量 hd=大容量 xl=超大容量)
    --define XXX   附加宏定义, 可重复(自动附带 USE_STDPERIPH_DRIVER)
    --hex          在工程文件里开启 HEX 输出
    --open         配置完成后直接用 Keil 打开
"""
import argparse
import os
import re
import shutil
import stat
import subprocess
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CODE_DIRS = ["library", "start", "user", "system", "hardware"]  # 要复制进当前目录的代码目录(system 放用户延时函数等)
STRUCTURE_DIRS = ["Objects", "Listings", "DebugConfig"]  # 项目结构目录, 创建时就存在
KEIL_UV4 = None
for _p in [r"D:\Keil_v5\UV4\UV4.exe", r"C:\Keil_v5\UV4\UV4.exe",
           r"C:\Keil\UV4\UV4.exe", r"D:\Keil\UV4\UV4.exe"]:
    if os.path.isfile(_p):
        KEIL_UV4 = _p
        break

# ---------------------------------------------------------------------------
# 型号识别
# ---------------------------------------------------------------------------
# 容量字母(型号第10位) -> (密度, 默认Flash KB, 默认RAM KB)
# 例: STM32F103C8  -> 第9位'C'=引脚数, 第10位'8'=容量  -> md 64K/20K
#     STM32F103ZET6 -> 第10位'E'=容量                  -> hd 512K/64K
CAPACITY_MAP = {
    "4": ("ld",  16,   4),
    "6": ("ld",  32,  10),
    "8": ("md",  64,  20),
    "B": ("md", 128,  20),
    "C": ("md", 256,  48),
    "E": ("hd", 512,  64),
    "F": ("xl", 768,  96),
    "G": ("xl", 1024, 96),
}
DENSITY_DEFINE = {
    "ld": "STM32F10X_LD",
    "md": "STM32F10X_MD",
    "hd": "STM32F10X_HD",
    "xl": "STM32F10X_XL",
}
DENSITY_STARTUP = {
    "ld": "startup_stm32f10x_ld.s",
    "md": "startup_stm32f10x_md.s",
    "hd": "startup_stm32f10x_hd.s",
    "xl": "startup_stm32f10x_xl.s",
}


def parse_device(device):
    """从型号名识别 密度/flash/ram, 如 STM32F103C8 -> (md, 64, 20); 识别失败返回 (None, None, None)"""
    d = (device or "").upper().strip()
    # STM32F103C8 / STM32F103ZET6: 第 10 个字符是容量字母(紧跟 "STM32F103" 的引脚字母之后)
    if d.startswith("STM32F103") and len(d) >= 11:
        cap = d[10]
        if cap in CAPACITY_MAP:
            return CAPACITY_MAP[cap]
    return None, None, None


def flm_for(flash_kb):
    """按 Flash 容量选择烧录算法(FLM)"""
    if flash_kb <= 16:
        return "STM32F10x_16", 0x4000
    if flash_kb <= 128:
        return "STM32F10x_128", 0x20000
    if flash_kb <= 512:
        return "STM32F10x_512", 0x80000
    return "STM32F10x_1024", 0x100000


# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
UVPROJX_TEMPLATE = r"""<?xml version="1.0" encoding="UTF-8" standalone="no" ?>
<Project xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:noNamespaceSchemaLocation="project_projx.xsd">

  <SchemaVersion>2.1</SchemaVersion>

  <Header>### uVision Project, (C) Keil Software</Header>

  <Targets>
    <Target>
      <TargetName>Target 1</TargetName>
      <ToolsetNumber>0x4</ToolsetNumber>
      <ToolsetName>ARM-ADS</ToolsetName>
      <pArmCC>5060960::V5.06 update 7 (build 960)::.\ARMCC</pArmCC>
      <pCCUsed>5060960::V5.06 update 7 (build 960)::.\ARMCC</pCCUsed>
      <uAC6>0</uAC6>
      <TargetOption>
        <TargetCommonOption>
          <Device>STM32F103C8</Device>
          <Vendor>STMicroelectronics</Vendor>
          <PackID>Keil.STM32F1xx_DFP.2.3.0</PackID>
          <PackURL>http://www.keil.com/pack/</PackURL>
          <Cpu>IRAM(0x20000000,0x00005000) IROM(0x08000000,0x00010000) CPUTYPE("Cortex-M3") CLOCK(12000000) ELITTLE</Cpu>
          <FlashUtilSpec></FlashUtilSpec>
          <StartupFile></StartupFile>
          <FlashDriverDll>UL2CM3(-S0 -C0 -P0 -FD20000000 -FC1000 -FN1 -FF0STM32F10x_128 -FS08000000 -FL020000 -FP0($$Device:STM32F103C8$Flash\STM32F10x_128.FLM))</FlashDriverDll>
          <DeviceId>0</DeviceId>
          <RegisterFile>$$Device:STM32F103C8$Device\Include\stm32f10x.h</RegisterFile>
          <MemoryEnv></MemoryEnv>
          <Cmp></Cmp>
          <Asm></Asm>
          <Linker></Linker>
          <OHString></OHString>
          <InfinionOptionDll></InfinionOptionDll>
          <SLE66CMisc></SLE66CMisc>
          <SLE66AMisc></SLE66AMisc>
          <SLE66LinkerMisc></SLE66LinkerMisc>
          <SFDFile>$$Device:STM32F103C8$SVD\STM32F103xx.svd</SFDFile>
          <bCustSvd>0</bCustSvd>
          <UseEnv>0</UseEnv>
          <BinPath></BinPath>
          <IncludePath></IncludePath>
          <LibPath></LibPath>
          <RegisterFilePath></RegisterFilePath>
          <DBRegisterFilePath></DBRegisterFilePath>
          <TargetStatus>
            <Error>0</Error>
            <ExitCodeStop>0</ExitCodeStop>
            <ButtonStop>0</ButtonStop>
            <NotGenerated>0</NotGenerated>
            <InvalidFlash>1</InvalidFlash>
          </TargetStatus>
          <OutputDirectory>.\Objects\</OutputDirectory>
          <OutputName>2222</OutputName>
          <CreateExecutable>1</CreateExecutable>
          <CreateLib>0</CreateLib>
          <CreateHexFile>0</CreateHexFile>
          <DebugInformation>1</DebugInformation>
          <BrowseInformation>1</BrowseInformation>
          <ListingPath>.\Listings\</ListingPath>
          <HexFormatSelection>1</HexFormatSelection>
          <Merge32K>0</Merge32K>
          <CreateBatchFile>0</CreateBatchFile>
          <BeforeCompile>
            <RunUserProg1>0</RunUserProg1>
            <RunUserProg2>0</RunUserProg2>
            <UserProg1Name></UserProg1Name>
            <UserProg2Name></UserProg2Name>
            <UserProg1Dos16Mode>0</UserProg1Dos16Mode>
            <UserProg2Dos16Mode>0</UserProg2Dos16Mode>
            <nStopU1X>0</nStopU1X>
            <nStopU2X>0</nStopU2X>
          </BeforeCompile>
          <BeforeMake>
            <RunUserProg1>0</RunUserProg1>
            <RunUserProg2>0</RunUserProg2>
            <UserProg1Name></UserProg1Name>
            <UserProg2Name></UserProg2Name>
            <UserProg1Dos16Mode>0</UserProg1Dos16Mode>
            <UserProg2Dos16Mode>0</UserProg2Dos16Mode>
            <nStopB1X>0</nStopB1X>
            <nStopB2X>0</nStopB2X>
          </BeforeMake>
          <AfterMake>
            <RunUserProg1>0</RunUserProg1>
            <RunUserProg2>0</RunUserProg2>
            <UserProg1Name></UserProg1Name>
            <UserProg2Name></UserProg2Name>
            <UserProg1Dos16Mode>0</UserProg1Dos16Mode>
            <UserProg2Dos16Mode>0</UserProg2Dos16Mode>
            <nStopA1X>0</nStopA1X>
            <nStopA2X>0</nStopA2X>
          </AfterMake>
          <SelectedForBatchBuild>0</SelectedForBatchBuild>
          <SVCSIdString></SVCSIdString>
        </TargetCommonOption>
        <CommonProperty>
          <UseCPPCompiler>0</UseCPPCompiler>
          <RVCTCodeConst>0</RVCTCodeConst>
          <RVCTZI>0</RVCTZI>
          <RVCTOtherData>0</RVCTOtherData>
          <ModuleSelection>0</ModuleSelection>
          <IncludeInBuild>1</IncludeInBuild>
          <AlwaysBuild>0</AlwaysBuild>
          <GenerateAssemblyFile>0</GenerateAssemblyFile>
          <AssembleAssemblyFile>0</AssembleAssemblyFile>
          <PublicsOnly>0</PublicsOnly>
          <StopOnExitCode>3</StopOnExitCode>
          <CustomArgument></CustomArgument>
          <IncludeLibraryModules></IncludeLibraryModules>
          <ComprImg>1</ComprImg>
        </CommonProperty>
        <DllOption>
          <SimDllName>SARMCM3.DLL</SimDllName>
          <SimDllArguments> -REMAP</SimDllArguments>
          <SimDlgDll>DCM.DLL</SimDlgDll>
          <SimDlgDllArguments>-pCM3</SimDlgDllArguments>
          <TargetDllName>SARMCM3.DLL</TargetDllName>
          <TargetDllArguments></TargetDllArguments>
          <TargetDlgDll>TCM.DLL</TargetDlgDll>
          <TargetDlgDllArguments>-pCM3</TargetDlgDllArguments>
        </DllOption>
        <DebugOption>
          <OPTHX>
            <HexSelection>1</HexSelection>
            <HexRangeLowAddress>0</HexRangeLowAddress>
            <HexRangeHighAddress>0</HexRangeHighAddress>
            <HexOffset>0</HexOffset>
            <Oh166RecLen>16</Oh166RecLen>
          </OPTHX>
        </DebugOption>
        <Utilities>
          <Flash1>
            <UseTargetDll>1</UseTargetDll>
            <UseExternalTool>0</UseExternalTool>
            <RunIndependent>0</RunIndependent>
            <UpdateFlashBeforeDebugging>1</UpdateFlashBeforeDebugging>
            <Capability>1</Capability>
            <DriverSelection>-1</DriverSelection>
          </Flash1>
          <bUseTDR>1</bUseTDR>
          <Flash2>BIN\UL2CM3.DLL</Flash2>
          <Flash3></Flash3>
          <Flash4></Flash4>
          <pFcarmOut></pFcarmOut>
          <pFcarmGrp></pFcarmGrp>
          <pFcArmRoot></pFcArmRoot>
          <FcArmLst>0</FcArmLst>
        </Utilities>
        <TargetArmAds>
          <ArmAdsMisc>
            <GenerateListings>0</GenerateListings>
            <asHll>1</asHll>
            <asAsm>1</asAsm>
            <asMacX>1</asMacX>
            <asSyms>1</asSyms>
            <asFals>1</asFals>
            <asDbgD>1</asDbgD>
            <asForm>1</asForm>
            <ldLst>0</ldLst>
            <ldmm>1</ldmm>
            <ldXref>1</ldXref>
            <BigEnd>0</BigEnd>
            <AdsALst>1</AdsALst>
            <AdsACrf>1</AdsACrf>
            <AdsANop>0</AdsANop>
            <AdsANot>0</AdsANot>
            <AdsLLst>1</AdsLLst>
            <AdsLmap>1</AdsLmap>
            <AdsLcgr>1</AdsLcgr>
            <AdsLsym>1</AdsLsym>
            <AdsLszi>1</AdsLszi>
            <AdsLtoi>1</AdsLtoi>
            <AdsLsun>1</AdsLsun>
            <AdsLven>1</AdsLven>
            <AdsLsxf>1</AdsLsxf>
            <RvctClst>0</RvctClst>
            <GenPPlst>0</GenPPlst>
            <AdsCpuType>"Cortex-M3"</AdsCpuType>
            <RvctDeviceName></RvctDeviceName>
            <mOS>0</mOS>
            <uocRom>0</uocRom>
            <uocRam>0</uocRam>
            <hadIROM>1</hadIROM>
            <hadIRAM>1</hadIRAM>
            <hadXRAM>0</hadXRAM>
            <uocXRam>0</uocXRam>
            <RvdsVP>0</RvdsVP>
            <RvdsMve>0</RvdsMve>
            <RvdsCdeCp>0</RvdsCdeCp>
            <hadIRAM2>0</hadIRAM2>
            <hadIROM2>0</hadIROM2>
            <StupSel>8</StupSel>
            <useUlib>0</useUlib>
            <EndSel>0</EndSel>
            <uLtcg>0</uLtcg>
            <nSecure>0</nSecure>
            <RoSelD>3</RoSelD>
            <RwSelD>3</RwSelD>
            <CodeSel>0</CodeSel>
            <OptFeed>0</OptFeed>
            <NoZi1>0</NoZi1>
            <NoZi2>0</NoZi2>
            <NoZi3>0</NoZi3>
            <NoZi4>0</NoZi4>
            <NoZi5>0</NoZi5>
            <Ro1Chk>0</Ro1Chk>
            <Ro2Chk>0</Ro2Chk>
            <Ro3Chk>0</Ro3Chk>
            <Ir1Chk>1</Ir1Chk>
            <Ir2Chk>0</Ir2Chk>
            <Ra1Chk>0</Ra1Chk>
            <Ra2Chk>0</Ra2Chk>
            <Ra3Chk>0</Ra3Chk>
            <Im1Chk>1</Im1Chk>
            <Im2Chk>0</Im2Chk>
            <OnChipMemories>
              <Ocm1>
                <Type>0</Type>
                <StartAddress>0x0</StartAddress>
                <Size>0x0</Size>
              </Ocm1>
              <Ocm2>
                <Type>0</Type>
                <StartAddress>0x0</StartAddress>
                <Size>0x0</Size>
              </Ocm2>
              <Ocm3>
                <Type>0</Type>
                <StartAddress>0x0</StartAddress>
                <Size>0x0</Size>
              </Ocm3>
              <Ocm4>
                <Type>0</Type>
                <StartAddress>0x0</StartAddress>
                <Size>0x0</Size>
              </Ocm4>
              <Ocm5>
                <Type>0</Type>
                <StartAddress>0x0</StartAddress>
                <Size>0x0</Size>
              </Ocm5>
              <Ocm6>
                <Type>0</Type>
                <StartAddress>0x0</StartAddress>
                <Size>0x0</Size>
              </Ocm6>
              <IRAM>
                <Type>0</Type>
                <StartAddress>0x20000000</StartAddress>
                <Size>0x5000</Size>
              </IRAM>
              <IROM>
                <Type>1</Type>
                <StartAddress>0x8000000</StartAddress>
                <Size>0x10000</Size>
              </IROM>
              <XRAM>
                <Type>0</Type>
                <StartAddress>0x0</StartAddress>
                <Size>0x0</Size>
              </XRAM>
              <OCR_RVCT1>
                <Type>1</Type>
                <StartAddress>0x0</StartAddress>
                <Size>0x0</Size>
              </OCR_RVCT1>
              <OCR_RVCT2>
                <Type>1</Type>
                <StartAddress>0x0</StartAddress>
                <Size>0x0</Size>
              </OCR_RVCT2>
              <OCR_RVCT3>
                <Type>1</Type>
                <StartAddress>0x0</StartAddress>
                <Size>0x0</Size>
              </OCR_RVCT3>
              <OCR_RVCT4>
                <Type>1</Type>
                <StartAddress>0x8000000</StartAddress>
                <Size>0x10000</Size>
              </OCR_RVCT4>
              <OCR_RVCT5>
                <Type>1</Type>
                <StartAddress>0x0</StartAddress>
                <Size>0x0</Size>
              </OCR_RVCT5>
              <OCR_RVCT6>
                <Type>0</Type>
                <StartAddress>0x0</StartAddress>
                <Size>0x0</Size>
              </OCR_RVCT6>
              <OCR_RVCT7>
                <Type>0</Type>
                <StartAddress>0x0</StartAddress>
                <Size>0x0</Size>
              </OCR_RVCT7>
              <OCR_RVCT8>
                <Type>0</Type>
                <StartAddress>0x0</StartAddress>
                <Size>0x0</Size>
              </OCR_RVCT8>
              <OCR_RVCT9>
                <Type>0</Type>
                <StartAddress>0x20000000</StartAddress>
                <Size>0x5000</Size>
              </OCR_RVCT9>
              <OCR_RVCT10>
                <Type>0</Type>
                <StartAddress>0x0</StartAddress>
                <Size>0x0</Size>
              </OCR_RVCT10>
            </OnChipMemories>
            <RvctStartVector></RvctStartVector>
          </ArmAdsMisc>
          <Cads>
            <interw>1</interw>
            <Optim>1</Optim>
            <oTime>0</oTime>
            <SplitLS>0</SplitLS>
            <OneElfS>1</OneElfS>
            <Strict>0</Strict>
            <EnumInt>0</EnumInt>
            <PlainCh>0</PlainCh>
            <Ropi>0</Ropi>
            <Rwpi>0</Rwpi>
            <wLevel>2</wLevel>
            <uThumb>0</uThumb>
            <uSurpInc>0</uSurpInc>
            <uC99>1</uC99>
            <uGnu>0</uGnu>
            <useXO>0</useXO>
            <v6Lang>3</v6Lang>
            <v6LangP>3</v6LangP>
            <vShortEn>1</vShortEn>
            <vShortWch>1</vShortWch>
            <v6Lto>0</v6Lto>
            <v6WtE>0</v6WtE>
            <v6Rtti>0</v6Rtti>
            <VariousControls>
              <MiscControls></MiscControls>
              <Define>USE_STDPERIPH_DRIVER</Define>
              <Undefine></Undefine>
              <IncludePath>.\start;.\library;.\user;.\system;.\hardware</IncludePath>
            </VariousControls>
          </Cads>
          <Aads>
            <interw>1</interw>
            <Ropi>0</Ropi>
            <Rwpi>0</Rwpi>
            <thumb>0</thumb>
            <SplitLS>0</SplitLS>
            <SwStkChk>0</SwStkChk>
            <NoWarn>0</NoWarn>
            <uSurpInc>0</uSurpInc>
            <useXO>0</useXO>
            <ClangAsOpt>1</ClangAsOpt>
            <VariousControls>
              <MiscControls></MiscControls>
              <Define></Define>
              <Undefine></Undefine>
              <IncludePath></IncludePath>
            </VariousControls>
          </Aads>
          <LDads>
            <umfTarg>1</umfTarg>
            <Ropi>0</Ropi>
            <Rwpi>0</Rwpi>
            <noStLib>0</noStLib>
            <RepFail>1</RepFail>
            <useFile>0</useFile>
            <TextAddressRange>0x08000000</TextAddressRange>
            <DataAddressRange>0x20000000</DataAddressRange>
            <pXoBase></pXoBase>
            <ScatterFile></ScatterFile>
            <IncludeLibs></IncludeLibs>
            <IncludeLibsPath></IncludeLibsPath>
            <Misc></Misc>
            <LinkerInputFile></LinkerInputFile>
            <DisabledWarnings></DisabledWarnings>
          </LDads>
        </TargetArmAds>
      </TargetOption>
      <Groups>
        <Group>
          <GroupName>start</GroupName>
          <Files>
            <File>
              <FileName>startup_stm32f10x_md.s</FileName>
              <FileType>2</FileType>
              <FilePath>.\start\startup_stm32f10x_md.s</FilePath>
            </File>
            <File>
              <FileName>core_cm3.c</FileName>
              <FileType>1</FileType>
              <FilePath>.\start\core_cm3.c</FilePath>
            </File>
            <File>
              <FileName>core_cm3.h</FileName>
              <FileType>5</FileType>
              <FilePath>.\start\core_cm3.h</FilePath>
            </File>
            <File>
              <FileName>stm32f10x.h</FileName>
              <FileType>5</FileType>
              <FilePath>.\start\stm32f10x.h</FilePath>
            </File>
            <File>
              <FileName>system_stm32f10x.c</FileName>
              <FileType>1</FileType>
              <FilePath>.\start\system_stm32f10x.c</FilePath>
            </File>
            <File>
              <FileName>system_stm32f10x.h</FileName>
              <FileType>5</FileType>
              <FilePath>.\start\system_stm32f10x.h</FilePath>
            </File>
          </Files>
        </Group>
        <Group>
          <GroupName>library</GroupName>
          <Files>
            <File>
              <FileName>misc.c</FileName>
              <FileType>1</FileType>
              <FilePath>.\library\misc.c</FilePath>
            </File>
            <File>
              <FileName>misc.h</FileName>
              <FileType>5</FileType>
              <FilePath>.\library\misc.h</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_adc.c</FileName>
              <FileType>1</FileType>
              <FilePath>.\library\stm32f10x_adc.c</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_adc.h</FileName>
              <FileType>5</FileType>
              <FilePath>.\library\stm32f10x_adc.h</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_bkp.c</FileName>
              <FileType>1</FileType>
              <FilePath>.\library\stm32f10x_bkp.c</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_bkp.h</FileName>
              <FileType>5</FileType>
              <FilePath>.\library\stm32f10x_bkp.h</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_can.c</FileName>
              <FileType>1</FileType>
              <FilePath>.\library\stm32f10x_can.c</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_can.h</FileName>
              <FileType>5</FileType>
              <FilePath>.\library\stm32f10x_can.h</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_cec.c</FileName>
              <FileType>1</FileType>
              <FilePath>.\library\stm32f10x_cec.c</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_cec.h</FileName>
              <FileType>5</FileType>
              <FilePath>.\library\stm32f10x_cec.h</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_crc.c</FileName>
              <FileType>1</FileType>
              <FilePath>.\library\stm32f10x_crc.c</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_crc.h</FileName>
              <FileType>5</FileType>
              <FilePath>.\library\stm32f10x_crc.h</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_dac.c</FileName>
              <FileType>1</FileType>
              <FilePath>.\library\stm32f10x_dac.c</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_dac.h</FileName>
              <FileType>5</FileType>
              <FilePath>.\library\stm32f10x_dac.h</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_dbgmcu.c</FileName>
              <FileType>1</FileType>
              <FilePath>.\library\stm32f10x_dbgmcu.c</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_dbgmcu.h</FileName>
              <FileType>5</FileType>
              <FilePath>.\library\stm32f10x_dbgmcu.h</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_dma.c</FileName>
              <FileType>1</FileType>
              <FilePath>.\library\stm32f10x_dma.c</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_dma.h</FileName>
              <FileType>5</FileType>
              <FilePath>.\library\stm32f10x_dma.h</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_exti.c</FileName>
              <FileType>1</FileType>
              <FilePath>.\library\stm32f10x_exti.c</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_exti.h</FileName>
              <FileType>5</FileType>
              <FilePath>.\library\stm32f10x_exti.h</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_flash.c</FileName>
              <FileType>1</FileType>
              <FilePath>.\library\stm32f10x_flash.c</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_flash.h</FileName>
              <FileType>5</FileType>
              <FilePath>.\library\stm32f10x_flash.h</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_fsmc.c</FileName>
              <FileType>1</FileType>
              <FilePath>.\library\stm32f10x_fsmc.c</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_fsmc.h</FileName>
              <FileType>5</FileType>
              <FilePath>.\library\stm32f10x_fsmc.h</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_gpio.c</FileName>
              <FileType>1</FileType>
              <FilePath>.\library\stm32f10x_gpio.c</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_gpio.h</FileName>
              <FileType>5</FileType>
              <FilePath>.\library\stm32f10x_gpio.h</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_i2c.c</FileName>
              <FileType>1</FileType>
              <FilePath>.\library\stm32f10x_i2c.c</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_i2c.h</FileName>
              <FileType>5</FileType>
              <FilePath>.\library\stm32f10x_i2c.h</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_iwdg.c</FileName>
              <FileType>1</FileType>
              <FilePath>.\library\stm32f10x_iwdg.c</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_iwdg.h</FileName>
              <FileType>5</FileType>
              <FilePath>.\library\stm32f10x_iwdg.h</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_pwr.c</FileName>
              <FileType>1</FileType>
              <FilePath>.\library\stm32f10x_pwr.c</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_pwr.h</FileName>
              <FileType>5</FileType>
              <FilePath>.\library\stm32f10x_pwr.h</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_rcc.c</FileName>
              <FileType>1</FileType>
              <FilePath>.\library\stm32f10x_rcc.c</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_rcc.h</FileName>
              <FileType>5</FileType>
              <FilePath>.\library\stm32f10x_rcc.h</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_rtc.c</FileName>
              <FileType>1</FileType>
              <FilePath>.\library\stm32f10x_rtc.c</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_rtc.h</FileName>
              <FileType>5</FileType>
              <FilePath>.\library\stm32f10x_rtc.h</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_sdio.c</FileName>
              <FileType>1</FileType>
              <FilePath>.\library\stm32f10x_sdio.c</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_sdio.h</FileName>
              <FileType>5</FileType>
              <FilePath>.\library\stm32f10x_sdio.h</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_spi.c</FileName>
              <FileType>1</FileType>
              <FilePath>.\library\stm32f10x_spi.c</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_spi.h</FileName>
              <FileType>5</FileType>
              <FilePath>.\library\stm32f10x_spi.h</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_tim.c</FileName>
              <FileType>1</FileType>
              <FilePath>.\library\stm32f10x_tim.c</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_tim.h</FileName>
              <FileType>5</FileType>
              <FilePath>.\library\stm32f10x_tim.h</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_usart.c</FileName>
              <FileType>1</FileType>
              <FilePath>.\library\stm32f10x_usart.c</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_usart.h</FileName>
              <FileType>5</FileType>
              <FilePath>.\library\stm32f10x_usart.h</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_wwdg.c</FileName>
              <FileType>1</FileType>
              <FilePath>.\library\stm32f10x_wwdg.c</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_wwdg.h</FileName>
              <FileType>5</FileType>
              <FilePath>.\library\stm32f10x_wwdg.h</FilePath>
            </File>
          </Files>
        </Group>
        <Group>
          <GroupName>system</GroupName>
          <Files>
            <File>
              <FileName>Delay.c</FileName>
              <FileType>1</FileType>
              <FilePath>.\system\Delay.c</FilePath>
            </File>
            <File>
              <FileName>Delay.h</FileName>
              <FileType>5</FileType>
              <FilePath>.\system\Delay.h</FilePath>
            </File>
          </Files>
        </Group>
        <Group>
          <GroupName>user</GroupName>
          <Files>
            <File>
              <FileName>main.c</FileName>
              <FileType>1</FileType>
              <FilePath>.\user\main.c</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_conf.h</FileName>
              <FileType>5</FileType>
              <FilePath>.\user\stm32f10x_conf.h</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_it.c</FileName>
              <FileType>1</FileType>
              <FilePath>.\user\stm32f10x_it.c</FilePath>
            </File>
            <File>
              <FileName>stm32f10x_it.h</FileName>
              <FileType>5</FileType>
              <FilePath>.\user\stm32f10x_it.h</FilePath>
            </File>
          </Files>
        </Group>
      </Groups>
    </Target>
  </Targets>

  <RTE>
    <apis/>
    <components/>
    <files/>
  </RTE>

  <LayerInfo>
    <Layers>
      <Layer>
        <LayName>2222</LayName>
        <LayPrjMark>1</LayPrjMark>
      </Layer>
    </Layers>
  </LayerInfo>

</Project>
"""


def build_uvprojx(name, device, density, flash_kb, ram_kb, clock,
                  defines, flm, flm_range, make_hex):
    t = UVPROJX_TEMPLATE
    t = t.replace("<Device>STM32F103C8</Device>", "<Device>%s</Device>" % device)
    t = t.replace("$$Device:STM32F103C8$", "$$Device:%s$" % device)
    t = t.replace(
        'IRAM(0x20000000,0x00005000) IROM(0x08000000,0x00010000) CPUTYPE("Cortex-M3") CLOCK(12000000) ELITTLE',
        'IRAM(0x20000000,%s) IROM(0x08000000,%s) CPUTYPE("Cortex-M3") CLOCK(%d) ELITTLE'
        % ("0x%08x" % (ram_kb * 1024), "0x%08x" % (flash_kb * 1024), clock))
    t = t.replace("-FF0STM32F10x_128", "-FF0" + flm)
    t = t.replace("STM32F10x_128.FLM", flm + ".FLM")
    t = t.replace("-FL020000", "-FL%06X" % flm_range)
    t = t.replace("<OutputName>2222</OutputName>", "<OutputName>%s</OutputName>" % name)
    t = t.replace("<LayName>2222</LayName>", "<LayName>%s</LayName>" % name)
    t = t.replace("0x5000", "0x%04x" % (ram_kb * 1024))    # OnChip IRAM / OCR_RVCT9 容量
    t = t.replace("0x10000", "0x%04x" % (flash_kb * 1024)) # OnChip IROM / OCR_RVCT4 容量
    t = t.replace("<Define>USE_STDPERIPH_DRIVER</Define>", "<Define>%s</Define>" % defines)
    t = t.replace("startup_stm32f10x_md.s", DENSITY_STARTUP[density])
    # system/hardware 组动态生成: 删掉模板里写死的 system 组, 按模板目录当前内容插入
    t = re.sub(r"\s*<Group>\s*<GroupName>system</GroupName>.*?</Group>",
               "", t, count=1, flags=re.S)
    for gname in ("system", "hardware"):
        g = build_dir_group(SCRIPT_DIR, gname)
        if g:
            t = t.replace("      </Groups>", "      " + g + "\n      </Groups>", 1)
    if make_hex:
        t = t.replace("<CreateHexFile>0</CreateHexFile>", "<CreateHexFile>1</CreateHexFile>")
    return t


UVOPTX_TEMPLATE = r"""<?xml version="1.0" encoding="UTF-8" standalone="no" ?>
<ProjectOpt xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:noNamespaceSchemaLocation="project_optx.xsd">

  <SchemaVersion>1.0</SchemaVersion>

  <Header>### uVision Project, (C) Keil Software</Header>

  <Extensions>
    <cExt>*.c</cExt>
    <aExt>*.s*; *.src; *.a*</aExt>
    <oExt>*.obj; *.o</oExt>
    <lExt>*.lib</lExt>
    <tExt>*.txt; *.h; *.inc; *.md</tExt>
    <pExt>*.plm</pExt>
    <CppX>*.cpp; *.cc; *.cxx</CppX>
    <nMigrate>0</nMigrate>
  </Extensions>

  <DaveTm>
    <dwLowDateTime>0</dwLowDateTime>
    <dwHighDateTime>0</dwHighDateTime>
  </DaveTm>

  <Target>
    <TargetName>Target 1</TargetName>
    <ToolsetNumber>0x4</ToolsetNumber>
    <ToolsetName>ARM-ADS</ToolsetName>
    <TargetOption>
      <CLKADS>12000000</CLKADS>
      <OPTTT>
        <gFlags>1</gFlags>
        <BeepAtEnd>1</BeepAtEnd>
        <RunSim>0</RunSim>
        <RunTarget>1</RunTarget>
        <RunAbUc>0</RunAbUc>
      </OPTTT>
      <OPTHX>
        <HexSelection>1</HexSelection>
        <FlashByte>65535</FlashByte>
        <HexRangeLowAddress>0</HexRangeLowAddress>
        <HexRangeHighAddress>0</HexRangeHighAddress>
        <HexOffset>0</HexOffset>
      </OPTHX>
      <OPTLEX>
        <PageWidth>79</PageWidth>
        <PageLength>66</PageLength>
        <TabStop>8</TabStop>
        <ListingPath>.\Listings\</ListingPath>
      </OPTLEX>
      <ListingPage>
        <CreateCListing>1</CreateCListing>
        <CreateAListing>1</CreateAListing>
        <CreateLListing>1</CreateLListing>
        <CreateIListing>0</CreateIListing>
        <AsmCond>1</AsmCond>
        <AsmSymb>1</AsmSymb>
        <AsmXref>0</AsmXref>
        <CCond>1</CCond>
        <CCode>0</CCode>
        <CListInc>0</CListInc>
        <CSymb>0</CSymb>
        <LinkerCodeListing>0</LinkerCodeListing>
      </ListingPage>
      <OPTXL>
        <LMap>1</LMap>
        <LComments>1</LComments>
        <LGenerateSymbols>1</LGenerateSymbols>
        <LLibSym>1</LLibSym>
        <LLines>1</LLines>
        <LLocSym>1</LLocSym>
        <LPubSym>1</LPubSym>
        <LXref>0</LXref>
        <LExpSel>0</LExpSel>
      </OPTXL>
      <OPTFL>
        <tvExp>1</tvExp>
        <tvExpOptDlg>0</tvExpOptDlg>
        <IsCurrentTarget>1</IsCurrentTarget>
      </OPTFL>
      <CpuCode>18</CpuCode>
      <DebugOpt>
        <uSim>0</uSim>
        <uTrg>1</uTrg>
        <sLdApp>1</sLdApp>
        <sGomain>1</sGomain>
        <sRbreak>1</sRbreak>
        <sRwatch>1</sRwatch>
        <sRmem>1</sRmem>
        <sRfunc>1</sRfunc>
        <sRbox>1</sRbox>
        <tLdApp>1</tLdApp>
        <tGomain>1</tGomain>
        <tRbreak>1</tRbreak>
        <tRwatch>1</tRwatch>
        <tRmem>1</tRmem>
        <tRfunc>0</tRfunc>
        <tRbox>1</tRbox>
        <tRtrace>1</tRtrace>
        <sRSysVw>1</sRSysVw>
        <tRSysVw>1</tRSysVw>
        <sRunDeb>0</sRunDeb>
        <sLrtime>0</sLrtime>
        <bEvRecOn>1</bEvRecOn>
        <bSchkAxf>0</bSchkAxf>
        <bTchkAxf>0</bTchkAxf>
        <nTsel>6</nTsel>
        <sDll></sDll>
        <sDllPa></sDllPa>
        <sDlgDll></sDlgDll>
        <sDlgPa></sDlgPa>
        <sIfile></sIfile>
        <tDll></tDll>
        <tDllPa></tDllPa>
        <tDlgDll></tDlgDll>
        <tDlgPa></tDlgPa>
        <tIfile></tIfile>
        <pMon>STLink\ST-LINKIII-KEIL_SWO.dll</pMon>
      </DebugOpt>
      <TargetDriverDllRegistry>
        <SetRegEntry>
          <Number>0</Number>
          <Key>ST-LINKIII-KEIL_SWO</Key>
          <Name>-UE1007200D0D2139393740544 -O206 -SF10000 -C0 -A0 -I0 -HNlocalhost -HP7184 -P1 -N00("") -D00(00000000) -L00(0) -TO131090 -TC10000000 -TT10000000 -TP21 -TDS8000 -TDT0 -TDC1F -TIEFFFFFFFF -TIP8 -FO15 -FD20000000 -FC1000 -FN1 -FF0STM32F10x_128.FLM -FS08000000 -FL020000 -FP0($$Device:STM32F103C8$Flash\STM32F10x_128.FLM)</Name>
        </SetRegEntry>
        <SetRegEntry>
          <Number>0</Number>
          <Key>UL2CM3</Key>
          <Name>UL2CM3(-S0 -C0 -P0 -FD20000000 -FC1000 -FN1 -FF0STM32F10x_128 -FS08000000 -FL020000 -FP0($$Device:STM32F103C8$Flash\STM32F10x_128.FLM))</Name>
        </SetRegEntry>
      </TargetDriverDllRegistry>
      <Breakpoint/>
      <Tracepoint>
        <THDelay>0</THDelay>
      </Tracepoint>
      <DebugFlag>
        <trace>0</trace>
        <periodic>1</periodic>
        <aLwin>0</aLwin>
        <aCover>0</aCover>
        <aSer1>0</aSer1>
        <aSer2>0</aSer2>
        <aPa>0</aPa>
        <viewmode>0</viewmode>
        <vrSel>0</vrSel>
        <aSym>0</aSym>
        <aTbox>0</aTbox>
        <AscS1>0</AscS1>
        <AscS2>0</AscS2>
        <AscS3>0</AscS3>
        <aSer3>0</aSer3>
        <eProf>0</eProf>
        <aLa>0</aLa>
        <aPa1>0</aPa1>
        <AscS4>0</AscS4>
        <aSer4>0</aSer4>
        <StkLoc>0</StkLoc>
        <TrcWin>0</TrcWin>
        <newCpu>0</newCpu>
        <uProt>0</uProt>
      </DebugFlag>
      <LintExecutable></LintExecutable>
      <LintConfigFile></LintConfigFile>
      <bLintAuto>0</bLintAuto>
      <bAutoGenD>0</bAutoGenD>
      <LntExFlags>0</LntExFlags>
      <pMisraName></pMisraName>
      <pszMrule></pszMrule>
      <pSingCmds></pSingCmds>
      <pMultCmds></pMultCmds>
      <pMisraNamep></pMisraNamep>
      <pszMrulep></pszMrulep>
      <pSingCmdsp></pSingCmdsp>
      <pMultCmdsp></pMultCmdsp>
      <DebugDescription>
        <Enable>1</Enable>
        <EnableFlashSeq>0</EnableFlashSeq>
        <EnableLog>0</EnableLog>
        <Protocol>2</Protocol>
        <DbgClock>10000000</DbgClock>
      </DebugDescription>
    </TargetOption>
  </Target>

  <Group>
    <GroupName>start</GroupName>
    <tvExp>0</tvExp>
    <tvExpOptDlg>0</tvExpOptDlg>
    <cbSel>0</cbSel>
    <RteFlg>0</RteFlg>
    <File>
      <GroupNumber>1</GroupNumber>
      <FileNumber>1</FileNumber>
      <FileType>2</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\start\startup_stm32f10x_md.s</PathWithFileName>
      <FilenameWithoutPath>startup_stm32f10x_md.s</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>1</GroupNumber>
      <FileNumber>2</FileNumber>
      <FileType>1</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\start\core_cm3.c</PathWithFileName>
      <FilenameWithoutPath>core_cm3.c</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>1</GroupNumber>
      <FileNumber>3</FileNumber>
      <FileType>5</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\start\core_cm3.h</PathWithFileName>
      <FilenameWithoutPath>core_cm3.h</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>1</GroupNumber>
      <FileNumber>4</FileNumber>
      <FileType>5</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\start\stm32f10x.h</PathWithFileName>
      <FilenameWithoutPath>stm32f10x.h</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>1</GroupNumber>
      <FileNumber>5</FileNumber>
      <FileType>1</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\start\system_stm32f10x.c</PathWithFileName>
      <FilenameWithoutPath>system_stm32f10x.c</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>1</GroupNumber>
      <FileNumber>6</FileNumber>
      <FileType>5</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\start\system_stm32f10x.h</PathWithFileName>
      <FilenameWithoutPath>system_stm32f10x.h</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
  </Group>

  <Group>
    <GroupName>library</GroupName>
    <tvExp>0</tvExp>
    <tvExpOptDlg>0</tvExpOptDlg>
    <cbSel>0</cbSel>
    <RteFlg>0</RteFlg>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>7</FileNumber>
      <FileType>1</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\misc.c</PathWithFileName>
      <FilenameWithoutPath>misc.c</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>8</FileNumber>
      <FileType>5</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\misc.h</PathWithFileName>
      <FilenameWithoutPath>misc.h</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>9</FileNumber>
      <FileType>1</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_adc.c</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_adc.c</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>10</FileNumber>
      <FileType>5</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_adc.h</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_adc.h</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>11</FileNumber>
      <FileType>1</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_bkp.c</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_bkp.c</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>12</FileNumber>
      <FileType>5</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_bkp.h</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_bkp.h</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>13</FileNumber>
      <FileType>1</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_can.c</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_can.c</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>14</FileNumber>
      <FileType>5</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_can.h</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_can.h</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>15</FileNumber>
      <FileType>1</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_cec.c</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_cec.c</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>16</FileNumber>
      <FileType>5</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_cec.h</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_cec.h</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>17</FileNumber>
      <FileType>1</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_crc.c</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_crc.c</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>18</FileNumber>
      <FileType>5</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_crc.h</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_crc.h</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>19</FileNumber>
      <FileType>1</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_dac.c</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_dac.c</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>20</FileNumber>
      <FileType>5</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_dac.h</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_dac.h</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>21</FileNumber>
      <FileType>1</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_dbgmcu.c</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_dbgmcu.c</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>22</FileNumber>
      <FileType>5</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_dbgmcu.h</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_dbgmcu.h</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>23</FileNumber>
      <FileType>1</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_dma.c</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_dma.c</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>24</FileNumber>
      <FileType>5</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_dma.h</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_dma.h</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>25</FileNumber>
      <FileType>1</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_exti.c</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_exti.c</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>26</FileNumber>
      <FileType>5</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_exti.h</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_exti.h</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>27</FileNumber>
      <FileType>1</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_flash.c</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_flash.c</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>28</FileNumber>
      <FileType>5</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_flash.h</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_flash.h</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>29</FileNumber>
      <FileType>1</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_fsmc.c</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_fsmc.c</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>30</FileNumber>
      <FileType>5</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_fsmc.h</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_fsmc.h</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>31</FileNumber>
      <FileType>1</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_gpio.c</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_gpio.c</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>32</FileNumber>
      <FileType>5</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_gpio.h</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_gpio.h</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>33</FileNumber>
      <FileType>1</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_i2c.c</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_i2c.c</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>34</FileNumber>
      <FileType>5</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_i2c.h</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_i2c.h</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>35</FileNumber>
      <FileType>1</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_iwdg.c</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_iwdg.c</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>36</FileNumber>
      <FileType>5</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_iwdg.h</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_iwdg.h</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>37</FileNumber>
      <FileType>1</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_pwr.c</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_pwr.c</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>38</FileNumber>
      <FileType>5</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_pwr.h</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_pwr.h</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>39</FileNumber>
      <FileType>1</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_rcc.c</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_rcc.c</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>40</FileNumber>
      <FileType>5</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_rcc.h</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_rcc.h</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>41</FileNumber>
      <FileType>1</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_rtc.c</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_rtc.c</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>42</FileNumber>
      <FileType>5</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_rtc.h</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_rtc.h</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>43</FileNumber>
      <FileType>1</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_sdio.c</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_sdio.c</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>44</FileNumber>
      <FileType>5</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_sdio.h</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_sdio.h</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>45</FileNumber>
      <FileType>1</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_spi.c</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_spi.c</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>46</FileNumber>
      <FileType>5</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_spi.h</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_spi.h</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>47</FileNumber>
      <FileType>1</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_tim.c</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_tim.c</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>48</FileNumber>
      <FileType>5</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_tim.h</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_tim.h</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>49</FileNumber>
      <FileType>1</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_usart.c</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_usart.c</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>50</FileNumber>
      <FileType>5</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_usart.h</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_usart.h</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>51</FileNumber>
      <FileType>1</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_wwdg.c</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_wwdg.c</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>2</GroupNumber>
      <FileNumber>52</FileNumber>
      <FileType>5</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\library\stm32f10x_wwdg.h</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_wwdg.h</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
  </Group>

  <Group>
    <GroupName>user</GroupName>
    <tvExp>1</tvExp>
    <tvExpOptDlg>0</tvExpOptDlg>
    <cbSel>0</cbSel>
    <RteFlg>0</RteFlg>
    <File>
      <GroupNumber>3</GroupNumber>
      <FileNumber>53</FileNumber>
      <FileType>1</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\user\main.c</PathWithFileName>
      <FilenameWithoutPath>main.c</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>3</GroupNumber>
      <FileNumber>54</FileNumber>
      <FileType>5</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\user\stm32f10x_conf.h</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_conf.h</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>3</GroupNumber>
      <FileNumber>55</FileNumber>
      <FileType>1</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\user\stm32f10x_it.c</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_it.c</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
    <File>
      <GroupNumber>3</GroupNumber>
      <FileNumber>56</FileNumber>
      <FileType>5</FileType>
      <tvExp>0</tvExp>
      <tvExpOptDlg>0</tvExpOptDlg>
      <bDave2>0</bDave2>
      <PathWithFileName>.\user\stm32f10x_it.h</PathWithFileName>
      <FilenameWithoutPath>stm32f10x_it.h</FilenameWithoutPath>
      <RteFlg>0</RteFlg>
      <bShared>0</bShared>
    </File>
  </Group>

</ProjectOpt>
"""


def build_uvoptx(device, flm, flm_range):
    t = UVOPTX_TEMPLATE
    t = t.replace("-UE1007200D0D2139393740544", "-UE")   # 清掉调试器序列号, Keil 自动识别
    t = t.replace("$$Device:STM32F103C8$", "$$Device:%s$" % device)
    t = t.replace("-FF0STM32F10x_128", "-FF0" + flm)
    t = t.replace("STM32F10x_128.FLM", flm + ".FLM")
    t = t.replace("-FL020000", "-FL%06X" % flm_range)
    return t


# ---------------------------------------------------------------------------
# 工程创建
# ---------------------------------------------------------------------------
def _on_rm_error(func, path, exc_info):
    """删除只读文件时先去掉只读属性再删(标准库源文件带 R 属性)"""
    os.chmod(path, stat.S_IWRITE)
    func(path)


def copy_tree_merge(src, dst):
    """把 src 复制到 dst, 已存在的文件跳过(不覆盖用户已有代码), 复制后去只读属性"""
    if not os.path.isdir(src):
        sys.exit("错误: 模板目录缺失 %s" % src)
    copied = 0
    for root, _dirs, files in os.walk(src):
        rel = os.path.relpath(root, src)
        target_dir = dst if rel == "." else os.path.join(dst, rel)
        os.makedirs(target_dir, exist_ok=True)
        for f in files:
            sp = os.path.join(root, f)
            tp = os.path.join(target_dir, f)
            if os.path.exists(tp):
                continue
            shutil.copy2(sp, tp)
            os.chmod(tp, stat.S_IWRITE)
            copied += 1
    return copied


def find_uvprojx(target):
    """返回目录里第一个 .uvprojx 文件路径, 没有则 None"""
    for f in os.listdir(target):
        if f.lower().endswith(".uvprojx"):
            return os.path.join(target, f)
    return None


def read_device_from_uvprojx(path):
    """从 Keil 工程文件读取 Device 名, 如 STM32F103C8"""
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            content = f.read()
    except OSError:
        return None
    m = re.search(r"<Device>([^<]*)</Device>", content)
    return m.group(1).strip() if m else None


def extract_group(template, gname):
    """从模板提取指定组的 XML 块"""
    m = re.search(r"<Group>\s*<GroupName>%s</GroupName>.*?</Group>" % gname, template, re.S)
    return m.group(0) if m else ""


def build_dir_group(base_dir, gname):
    """从 base_dir/<gname> 目录动态生成 <Group> XML 块.

    system/hardware 是用户自己的代码目录(延时函数/外设驱动), 文件列表
    跟随目录内容——以后往目录里加新文件(如 OLED.c), 配置自动跟上,
    无需改脚本。返回的块以 <Group> 开头(与 extract_group 风格一致)。
    """
    src_dir = os.path.join(base_dir, gname)
    if not os.path.isdir(src_dir):
        return ""
    lines = ["<Group>", "          <GroupName>%s</GroupName>" % gname, "          <Files>"]
    n = 0
    for f in sorted(os.listdir(src_dir)):
        lower = f.lower()
        ftype = "1" if lower.endswith(".c") else ("5" if lower.endswith(".h") else None)
        if ftype is None:
            continue
        lines.append("            <File>")
        lines.append("              <FileName>%s</FileName>" % f)
        lines.append("              <FileType>%s</FileType>" % ftype)
        lines.append("              <FilePath>.\\%s\\%s</FilePath>" % (gname, f))
        lines.append("            </File>")
        n += 1
    lines.append("          </Files>")
    lines.append("        </Group>")
    if n == 0:
        return ""
    return "\n".join(lines)


def build_hardware_group():
    """从模板 hardware 目录动态生成组(见 build_dir_group)"""
    return build_dir_group(SCRIPT_DIR, "hardware")


def backup_file(path):
    """覆盖写回前先备份一份 .bak(仅保留最近一次), 防改写出错导致工程文件丢失"""
    if os.path.isfile(path):
        bak = path + ".bak"
        try:
            shutil.copy2(path, bak)
        except OSError:
            pass


def configure_uvprojx(path, density, defines, make_hex):
    """在原有 Keil 工程文件基础上添加: 缺失的组 + Define + IncludePath (+ HEX),
    其余内容(Device/Target 选项等)原样保留。写回前自动备份 .bak。"""
    backup_file(path)
    with open(path, encoding="utf-8", errors="replace") as f:
        content = f.read()

    # 0b. 删除 Keil 新建工程自带的空组 "Source Group 1"(组内无文件才删,
    #     用户在 Keil 里往这个组加过文件则保留)
    m1 = re.search(r"<Group>\s*<GroupName>Source Group 1</GroupName>.*?</Group>",
                   content, re.S)
    if m1:
        if re.search(r"<File>", m1.group(0)):
            print("  保留 Source Group 1(组内已有文件)")
        else:
            content, _ = re.subn(r"\s*<Group>\s*<GroupName>Source Group 1</GroupName>.*?</Group>",
                                 "", content, count=1, flags=re.S)
            print("  已删除 Keil 新建工程自带的空组 Source Group 1")

    # 1. 追加缺失的组(已有同名组不动, 用户自己加的组保留);
    #    system/hardware 是动态组: 每次按工程目录当前内容重建(新增文件自动跟上)
    proj_dir = os.path.dirname(path)
    existing = set(re.findall(r"<GroupName>([^<]*)</GroupName>", content))
    added = []
    for gname in ("start", "library", "system", "user", "hardware"):
        if gname in ("system", "hardware"):
            g = build_dir_group(proj_dir, gname)   # 跟随工程目录, 不是模板
            if gname in existing:
                if g:   # 有内容 → 重建替换旧组块
                    content, n = re.subn(
                        r"<Group>\s*<GroupName>%s</GroupName>.*?</Group>" % gname,
                        lambda m: "      " + g, content, count=1, flags=re.S)
                else:   # 目录已空/删除 → 移除旧组块(不残留失效条目)
                    content, n = re.subn(
                        r"\s*<Group>\s*<GroupName>%s</GroupName>.*?</Group>" % gname,
                        "", content, count=1, flags=re.S)
            else:
                if not g:
                    continue
                content, n = re.subn(r"</Groups>",
                                     lambda m: "      " + g + "\n      </Groups>",
                                     content, count=1)
            if n:
                added.append(gname)
            continue
        if gname in existing:
            continue
        g = extract_group(UVPROJX_TEMPLATE, gname)
        if not g:
            continue
        g = g.replace("startup_stm32f10x_md.s", DENSITY_STARTUP[density])
        content, n = re.subn(r"</Groups>",
                             lambda m: "      " + g + "\n      </Groups>", content, count=1)
        if n:
            added.append(gname)
    if not added and not existing:
        sys.exit("错误: %s 里没有 <Groups> 段, 无法添加源文件组" % os.path.basename(path))

    # 2. C 编译器(Cads)的 Define + IncludePath
    #    (注意 <IncludePath> 在文件里有 3 处: TargetCommonOption/Cads/Aads, 必须精确改 Cads 的)
    def _cads_repl(m):
        block = m.group(0)
        block = re.sub(r"<Define>[^<]*</Define>",
                       lambda _: "<Define>%s</Define>" % defines, block, count=1)
        block = re.sub(r"<IncludePath>[^<]*</IncludePath>",
                       lambda _: "<IncludePath>.\\start;.\\library;.\\user;.\\system;.\\hardware</IncludePath>",
                       block, count=1)
        # 对齐模板: 开 C99(标准库模板代码用 C99 写法, Keil 默认关闭)
        block = re.sub(r"<uC99>0</uC99>",
                       lambda _: "<uC99>1</uC99>", block, count=1)
        return block

    content, n = re.subn(r"<Cads>.*?</VariousControls>", _cads_repl, content, count=1, flags=re.S)
    if not n:
        print("  警告: 未找到 <Cads> 段, 请手动在 Options 里添加 Define/IncludePath")

    # 3. 强制使用 ARM Compiler 5 (uAC6=0)
    #    标准库 V3.5 的 core_cm3.c 裸函数(naked)语法只支持 AC5,
    #    Keil 新工程默认 AC6(V6.x) 编译会报 4 个 error
    content, n6 = re.subn(r"<uAC6>1</uAC6>", "<uAC6>0</uAC6>", content, count=1)
    if not n6:  # 没有 uAC6 元素时, 在 <pCCUsed> 后补一个
        content, n6 = re.subn(r"(<pCCUsed>[^<]*</pCCUsed>\s*)",
                              lambda m: m.group(1) + "      <uAC6>0</uAC6>\n",
                              content, count=1)
    if not n6:
        print("  警告: 未找到 <uAC6>/<pCCUsed>, 请确认编译器为 ARM Compiler 5")

    # 4. 可选: 生成 HEX 文件
    if make_hex:
        content, n = re.subn(r"<CreateHexFile>0</CreateHexFile>",
                             lambda m: "<CreateHexFile>1</CreateHexFile>", content, count=1)

    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)
    print("  已修改 %s: 添加组 %s, Define=%s" % (os.path.basename(path), "+".join(added) or "无(已存在)", defines))


STLINK_NTSEL = 6
STLINK_PMON = r"STLink\ST-LINKIII-KEIL_SWO.dll"


def configure_uvoptx(path):
    """配置 uvoptx(调试器选项): Options for Target -> Debug -> Use 设为 ST-Link Debugger.
    uvprojx 不存调试器选择(新版 Keil 格式), 调试器在 uvoptx 的 <DebugOpt> 段:
    <nTsel>6</nTsel> 即 ST-Link, <pMon> 为监控 DLL. uvoptx 缺失时用模板生成."""
    if not os.path.isfile(path):
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(UVOPTX_TEMPLATE)
        print("  已生成 %s (模板配置, 含 ST-Link 调试器)" % os.path.basename(path))
        return
    backup_file(path)

    with open(path, encoding="utf-8", errors="replace") as f:
        content = f.read()

    def _debugopt_repl(m):
        block = m.group(0)
        block = re.sub(r"<nTsel>\d+</nTsel>",
                       lambda _: "<nTsel>%d</nTsel>" % STLINK_NTSEL, block, count=1)
        block = re.sub(r"<pMon>[^<]*</pMon>",
                       lambda _: "<pMon>%s</pMon>" % STLINK_PMON, block, count=1)
        if "<nTsel>" not in block:  # 缺失时补上
            block = re.sub(r"<bTchkAxf>\d+</bTchkAxf>",
                           lambda mm: mm.group(0) + "\n        <nTsel>%d</nTsel>" % STLINK_NTSEL,
                           block, count=1)
        if "<pMon>" not in block:
            block = re.sub(r"</DebugOpt>",
                           lambda mm: "        <pMon>%s</pMon>\n%s" % (STLINK_PMON, mm.group(0)),
                           block, count=1)
        return block

    content, n = re.subn(r"<DebugOpt>.*?</DebugOpt>", _debugopt_repl, content, count=1, flags=re.S)
    if not n:
        print("  警告: uvoptx 里没有 <DebugOpt> 段, 请手动在 Options for Target -> Debug 选 ST-Link Debugger")
        return
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)
    print("  已设置 %s: Debug 调试器 = ST-Link Debugger" % os.path.basename(path))


CLOCK_HZ = 8000000  # HSE 外部晶振频率(用于新建工程文件时写 Cpu 的 CLOCK 参数)


def init_project(device, density, flash_kb, ram_kb, extra_defines, make_hex):
    """就地初始化: 复制标准库代码 + 配置 Keil 工程.

    已有 .uvprojx → 在其基础上添加组/Define/IncludePath(保留用户改动);
    没有 .uvprojx → 直接用模板生成完整的 .uvprojx + .uvoptx(一次运行完成)。
    """
    if density not in DENSITY_DEFINE:
        sys.exit("错误: 未知密度 %r (可选 ld/md/hd/xl)" % density)

    target = os.path.abspath(os.getcwd())

    # 安全保护: 不允许在模板目录本身运行(会污染模板)
    if os.path.normcase(target) == os.path.normcase(SCRIPT_DIR):
        sys.exit("错误: 当前目录是模板目录, 请在新建的工程文件夹内运行本脚本")

    # 0. 找已有的 Keil 工程文件(名字由 Keil 决定, 不一定等于文件夹名)
    uvprojx = find_uvprojx(target)
    generated = False
    if uvprojx is None:
        # 没有工程文件 → 自动生成完整工程(无需先在 Keil 手动新建)
        proj_name = os.path.basename(target) or "Project"
        uvprojx = os.path.join(target, proj_name + ".uvprojx")
        defines = ";".join(["USE_STDPERIPH_DRIVER"] + extra_defines)
        flm, flm_range = flm_for(flash_kb)
        with open(uvprojx, "w", encoding="utf-8", newline="\n") as f:
            f.write(build_uvprojx(proj_name, device, density, flash_kb, ram_kb,
                                  CLOCK_HZ, defines, flm, flm_range, make_hex))
        print("  已生成工程文件: %s (自动创建)" % os.path.basename(uvprojx))
        uvoptx = os.path.join(target, proj_name + ".uvoptx")
        with open(uvoptx, "w", encoding="utf-8", newline="\n") as f:
            f.write(build_uvoptx(device, flm, flm_range))
        print("  已生成调试配置文件: %s (ST-Link)" % os.path.basename(uvoptx))
        generated = True

    # 1. 复制代码(合并模式: 已有文件不覆盖, 用户已写的 main.c 等保留)
    print("复制模板代码到当前目录...")
    for d in CODE_DIRS:
        n = copy_tree_merge(os.path.join(SCRIPT_DIR, d), os.path.join(target, d))
        print("  %s/: 补齐 %d 个文件" % (d, n))

    # 1b. 项目结构目录(与原模板一致, 创建时就存在)
    for d in STRUCTURE_DIRS:
        os.makedirs(os.path.join(target, d), exist_ok=True)

    # 2. 计算配置(密度宏由 Keil 按 Device 自动注入, Define 只放 USE_STDPERIPH_DRIVER)
    defines = ";".join(["USE_STDPERIPH_DRIVER"] + extra_defines)

    # 3. 配置 uvprojx: 已有工程加缺失组, 自动生成的工程为幂等兜底
    #    (统一保证 IncludePath 含 .\system、开 C99、AC5 编译器)
    configure_uvprojx(uvprojx, density, defines, make_hex)

    # 3b. 配置 uvoptx(同名文件): Debug 调试器设为 ST-Link
    uvoptx = os.path.join(target, os.path.splitext(os.path.basename(uvprojx))[0] + ".uvoptx")
    configure_uvoptx(uvoptx)

    print("=" * 56)
    print("  工程配置完成: %s" % target)
    print("  工程文件: %s (%s)" % (os.path.basename(uvprojx),
          "自动生成" if generated else "原有, 已添加配置"))
    print("  芯片: %s  密度: %s  启动文件: %s" % (device, density.upper(), DENSITY_STARTUP[density]))
    print("  宏定义: %s" % defines)
    print("  已添加组: start / library / system / user / hardware")
    print("=" * 56)
    return target


def cmd_clean(path):
    """清理编译产物文件, 保留目录结构(Objects/Listings/DebugConfig 不删)和代码。
    只删除 Objects/Listings 下的 .o/.d/.crf/.axf/.hex/.map 等编译产物,
    绝不碰源码目录(library/start/user/system/hardware)。"""
    # 先统计再确认: 防误删
    targets = []
    for item in ("Objects", "Listings"):
        p = os.path.join(path, item)
        if not os.path.isdir(p):
            continue
        for f in os.listdir(p):
            fp = os.path.join(p, f)
            if os.path.isfile(fp):
                targets.append(fp)
    if not targets:
        print("没有可清理的编译产物 (Objects/Listings 为空)")
        print("目录: %s" % path)
        return
    print("将删除 %d 个编译产物文件 (仅 Objects/Listings 下, 源码不受影响)" % len(targets))
    try:
        r = input("确认清理? [y/N]: ").strip().lower()
    except EOFError:
        r = "n"
    if r != "y":
        print("已取消")
        return
    removed = 0
    for fp in targets:
        try:
            os.remove(fp)
            removed += 1
        except OSError:
            pass
    print("已清理 %d 个编译产物文件 (目录结构保留)" % removed)
    print("目录: %s" % path)


# ---------------------------------------------------------------------------
def main():
    argv = sys.argv[1:]

    # clean 子命令: 清理编译产物(默认清理当前目录)
    if argv and argv[0] == "clean":
        cmd_clean(os.path.abspath(argv[1]) if len(argv) > 1 else os.getcwd())
        return

    ap = argparse.ArgumentParser(description="STM32F103 标准库 Keil 工程配置脚本(在已有 uvprojx 基础上添加)",
                                 usage="%(prog)s [--device 型号] [选项]  或  %(prog)s clean",
                                 epilog="在 Keil 新建的工程文件夹内运行; 模板目录: %s" % SCRIPT_DIR)
    ap.add_argument("--device", default=None, help="芯片型号, 默认读工程文件里的 Device")
    ap.add_argument("--density", choices=sorted(DENSITY_DEFINE), help="密度, 默认按型号自动")
    ap.add_argument("--define", action="append", default=[], help="附加宏定义(可重复)")
    ap.add_argument("--hex", action="store_true", help="开启 HEX 输出")
    ap.add_argument("--open", action="store_true", help="配置完成后直接用 Keil 打开")
    args = ap.parse_args(argv)

    # ---------- 标题 ----------
    print("")
    print("=" * 54)
    print("  STM32F10x 标准库 Keil 工程配置")
    print("  当前目录: %s" % os.getcwd())
    print("=" * 54)

    # ---------- 芯片型号: 优先 --device, 否则读 Keil 工程文件里的 Device, 最后默认 C8 ----------
    interactive = args.device is None
    uvprojx = find_uvprojx(os.getcwd())
    if args.device:
        device = args.device
    elif uvprojx:
        device = read_device_from_uvprojx(uvprojx) or "STM32F103C8"
        print("  从工程文件读取芯片: %s" % device)
    else:
        device = "STM32F103C8"
        print("  未找到 .uvprojx → 将自动生成完整工程文件")

    density, flash_kb, ram_kb = parse_device(device)
    if density is None:
        print("警告: 无法从 %s 识别密度, 用默认 MD (64K/20K)" % device)
        density, flash_kb, ram_kb = "md", 64, 20
    if args.density:
        density = args.density

    # ---------- 配置: 在原有 Keil 工程文件基础上添加(没有工程文件则自动生成) ----------
    target = init_project(device, density, flash_kb, ram_kb, args.define, args.hex)
    uvprojx = find_uvprojx(target)

    # ---------- 完成提示 ----------
    print("  工程配置完成")
    print("  下一步:")
    print("    双击打开: %s" % uvprojx)
    print("    Keil 中 F7 编译, F8 下载")

    # ---------- 打开 Keil ----------
    do_open = args.open or (interactive and KEIL_UV4)
    if do_open and KEIL_UV4:
        if interactive:
            try:
                r = input("用 Keil 打开工程? [y/N]: ").strip().lower()
            except EOFError:
                r = "n"
            if r != "y":
                return
        subprocess.Popen([KEIL_UV4, uvprojx])
    elif do_open:
        print("未找到 Keil (UV4.exe), 请手动打开 %s.uvprojx" % os.path.basename(uvprojx))


if __name__ == "__main__":
    main()
