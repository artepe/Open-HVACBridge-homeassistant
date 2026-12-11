# Legacy Ouflex interoperability notes

## RPC

The wrapper SHA-256 is `00931ab48284be081620c6cb39e52814e4283eb07b223e75e34fd7b71e082994`. Capstone and pefile traced the client stubs and the switch at VA 0x100100c0. The classifications below are **VERIFIED static** for this build only. A stub is evidence of client capability. The controller implementation may differ. Only the three application reads listed in the README are enabled.

| Program v1 | Procedure | Observed role |
| --- | --- | --- |
| Device 0x20000004 | 1–2 | transfer package to / from device |
| Device | 3 | remove device folder |
| Device | 4–5 | transfer file to / from device |
| Device | 6 | command |
| Device | 7–8 | environment setter / getter |
| Device | 9 | directory data |
| Platform 0x2000000B | 1–2 | create / delete object |
| Platform | 3 | object list, unavailable in this run |
| Platform | 4–5 | read / write property |
| Platform | 6–7 | register / unregister listener |
| Platform | 8–10 | acknowledgement callback, alarm acknowledgement, notification received |
| Platform | 11–13 | subscribe, unsubscribe, value change received |
| Platform | 14–15 | debug level and debug message |

Device download follows wrapper 0x10004670 through 0x10001f20 to an XDR string argument. Result decoder 0x10002290 handles a name, discriminated string union, three strings and counted bytes. The SDK rejects empty content because it cannot distinguish a failed read from a zero-length file. Directory replies start with a path row and use linked XDR entries. Platform values carry a status, pointer flag, typed value and continuation. For strings respect the actual length after the padded field. Extra bytes inside the allocation are not text and must stay private.

At 0x10012800 the type dispatch uses 1 for Boolean as unsigned byte, 2–4 for unsigned 8/16/32, 5–7 for signed 8/16/32, 8/9 for float/double, 10 for string and 29 for unsigned 32-bit enum storage. The scalar string draft follows the earlier lab script. No new hardware write tests. Ouman6000.dll exports a separate DATAMANAGER interface. oncrpc.dll supplies XDR and transport.

## Application and display

The live application's XML links applications to primitives, functions and indexed pins. A zero object ID is excluded from coverage. Packed records have a little-endian ID at offset zero and a name from offset four. Observed strides are 280 for softpoints, 1276 for analog values and 1278 for binary values. Unexplained bytes are not exported. A pin property is evidence of a reference, not a complete list of readable or writable properties.

Text objects have typed property headers, numbered rows and semicolon-terminated values. Duplicate property headers occur. A local UI service points through property 565 to a class 29 menu. Parallel arrays 210, 211 and 566 hold labels, four-field references and display parameters. Stored row zero corresponds to RPC index one. RPC index zero returned the array count. The first menu label and a reference to its eleven-row submenu were read. No physical screenshot or deployed edit was verified. The standalone Finnish language file did not supply this title. Two alarm objects mix raw A3 separators with UTF-8. Their diagnostic view substitutes a vertical bar for the separator.

dnfile and dncil show ProjectManager build handler 0x06000063 calling BuildAll then SaveDataToFolder. In OuFlexDevice.dll, CApplicationDataConverter.ConvertDataToDevice 0x06000315 calls createConfigXml 0x06000320, emitting applications.xml with execution intervals, primitive filenames, pin types, object IDs, property IDs and array indices. CUIDataConverter 0x0600021d assigns main menu references. ApplicationBuilderData 0x06000199 and BacnetObjectClasses 0x06000b8f construct curve menu items. The folder loader 0x06000149 can remove directories before package transfer. No vendor code was executed. Binary project compilation, remote deployment and permission semantics remain unresolved.

The local firmware comparison is **2.3.2**, not a match for the live platform. Its libsvobject.so dispatches property 210 to a separate array branch. Its libuiserviceobject.so and libtextui.so expose UI service property and menu routines. No matching libobjectmanager.so, MainMenu.mnu or Wizards.mnu was found in the examined trees. Newer Ouflex A menu files are a separate comparison format.

Earlier inputs included the lab scripts and captures, RTU report, Ethernet maps and backup, Service Pro driver, the ouflex-lab, advanced-research, issue-34 and discovery branches and [the archived BA Tool reference](https://github.com/Maxxis20/ouflex-ba-tool-skill/tree/16e88712be22f6b44e118359522b8f62c49c698b). Its Windows editor automation is for another tool version. No vendor binaries, target files or third-party scripts are bundled.
