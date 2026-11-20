<#import "template.ftl" as layout>
<@layout.emailLayout>
${kcSanitize(msg("emailCodeBodyHtml", code, (ttl / 60)?round))?no_esc}
</@layout.emailLayout>
