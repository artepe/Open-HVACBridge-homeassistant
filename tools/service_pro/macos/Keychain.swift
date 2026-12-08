import Foundation
import Security

let arguments = CommandLine.arguments
guard arguments.count == 3 else { exit(64) }
let action = arguments[1]
let identifier = arguments[2]
let query: [String: Any] = [
    kSecClass as String: kSecClassGenericPassword,
    kSecAttrService as String: "org.openhvac.servicepro.ai",
    kSecAttrAccount as String: identifier
]
switch action {
case "set":
    let data = FileHandle.standardInput.readDataToEndOfFile()
    guard !data.isEmpty, data.count <= 1024 else { exit(64) }
    let status = SecItemUpdate(query as CFDictionary, [kSecValueData as String: data] as CFDictionary)
    if status == errSecItemNotFound {
        var item = query
        item[kSecValueData as String] = data
        guard SecItemAdd(item as CFDictionary, nil) == errSecSuccess else { exit(1) }
    } else if status != errSecSuccess {
        exit(1)
    }
case "get":
    var request = query
    request[kSecReturnData as String] = true
    request[kSecMatchLimit as String] = kSecMatchLimitOne
    var item: CFTypeRef?
    guard SecItemCopyMatching(request as CFDictionary, &item) == errSecSuccess,
          let value = item as? Data else { exit(1) }
    try FileHandle.standardOutput.write(contentsOf: value)
default:
    exit(64)
}
