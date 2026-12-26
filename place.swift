// Prints the city for a latitude and longitude, using Apple's geocoder.
import CoreLocation
let a = CommandLine.arguments
guard a.count == 3, let lat = Double(a[1]), let lon = Double(a[2]) else { exit(2) }
CLGeocoder().reverseGeocodeLocation(CLLocation(latitude: lat, longitude: lon)) { p, _ in
    guard let city = p?.first?.locality ?? p?.first?.administrativeArea else { exit(1) }
    print(city)
    exit(0)
}
RunLoop.main.run(until: Date(timeIntervalSinceNow: 8))
exit(1)
