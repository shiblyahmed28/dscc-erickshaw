/// `GET /public/citizen/code/`: the server's rules of a code and a password.
class CodeRules {
  const CodeRules({
    required this.codeLength,
    required this.resendSeconds,
    required this.validMinutes,
    required this.passwordRuleBn,
    required this.passwordRuleEn,
  });

  final int codeLength;
  final int resendSeconds;
  final int validMinutes;
  final String passwordRuleBn;
  final String passwordRuleEn;

  String passwordRule(String lang) =>
      lang == 'bn' ? passwordRuleBn : passwordRuleEn;

  factory CodeRules.fromJson(Map<String, dynamic> json) => CodeRules(
    codeLength: json['code_length'] as int,
    resendSeconds: json['resend_seconds'] as int,
    validMinutes: json['valid_minutes'] as int,
    passwordRuleBn: json['password_rule_bn'] as String,
    passwordRuleEn: json['password_rule_en'] as String,
  );
}
