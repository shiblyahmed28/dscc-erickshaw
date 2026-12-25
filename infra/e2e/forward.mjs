// The browser tests run in a network of their own (X11). With the computer's own network, every
// container that starts or stops anywhere on the machine makes Chrome drop its open requests
// (net::ERR_NETWORK_CHANGED). The pages, Keycloak's token issuer and the links in the mails still
// say http://localhost:<port>, so this passes each of those ports on to its service.
//
// E2E_FORWARD="8090=nginx:8090 8081=keycloak:8080 …"
import net from 'node:net'

for (const rule of (process.env.E2E_FORWARD ?? '').split(/\s+/).filter(Boolean)) {
  const match = /^(\d+)=([\w.-]+):(\d+)$/.exec(rule)
  if (!match) throw new Error(`E2E_FORWARD: cannot read "${rule}"`)
  const [, port, host, target] = match
  for (const address of ['127.0.0.1', '::1']) {
    net
      .createServer({ allowHalfOpen: true }, (client) => {
        const service = net.connect({ host, port: Number(target), allowHalfOpen: true })
        client.pipe(service).pipe(client)
        client.on('error', () => service.destroy())
        service.on('error', () => client.destroy())
        client.on('close', () => service.destroy())
        service.on('close', () => client.destroy())
      })
      .on('error', (error) => {
        // a container without IPv6 has no ::1; a port that is taken is a real fault
        if (address === '::1' && error.code !== 'EADDRINUSE') return
        console.error(`E2E_FORWARD ${rule}: ${error.message}`)
        process.exit(1)
      })
      .listen(Number(port), address)
  }
}
