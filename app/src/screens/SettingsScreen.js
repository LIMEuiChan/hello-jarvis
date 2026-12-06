// 설정: 서버 주소 (주소가 바뀌어도 앱을 다시 빌드하지 않게)
import { useEffect, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, Text, TextInput, View } from 'react-native';
import { getServerUrl, health, setServerUrl } from '../api';
import { C, s } from '../theme';

export default function SettingsScreen() {
  const [url, setUrl] = useState('');
  const [status, setStatus] = useState('');
  const [checking, setChecking] = useState(false);

  useEffect(() => {
    getServerUrl().then(setUrl);
  }, []);

  const save = async () => {
    const saved = await setServerUrl(url);
    setUrl(saved);
    setStatus(saved ? '저장했어요. 연결 확인을 눌러 보세요.' : '가짜 데이터 모드로 바꿨어요.');
  };

  const check = async () => {
    setChecking(true);
    setStatus('');
    try {
      await setServerUrl(url);
      const h = await health();
      setStatus(`연결 성공 · OCR: ${h.ocr_backend} · 서버 기준 날짜: ${h.today}`);
    } catch (e) {
      setStatus(`연결 실패: ${e.message}`);
    } finally {
      setChecking(false);
    }
  };

  return (
    <ScrollView style={s.screen} contentContainerStyle={s.pad}>
      <Text style={s.h1}>설정</Text>

      <Text style={s.label}>서버 주소</Text>
      <TextInput
        style={s.input}
        value={url}
        onChangeText={setUrl}
        placeholder="http://서버를 띄운 PC 주소:5050"
        placeholderTextColor="#aaa"
        autoCapitalize="none"
        autoCorrect={false}
        keyboardType="url"
      />
      <Text style={[s.sub, { marginTop: 6 }]}>
        비워 두면 가짜 데이터 모드예요. 서버를 띄운 PC의 주소를 넣어 주세요. 보드(NPU)를 쓸 때는 보드로 SSH 터널을 연 PC 주소예요. 폰과 PC는 같은 와이파이(또는 Tailscale)에 있어야 해요.
      </Text>

      <View style={[s.row, { gap: 10 }]}>
        <Pressable style={[s.btnGhost, { flex: 1 }]} onPress={save}>
          <Text style={s.btnGhostText}>저장</Text>
        </Pressable>
        <Pressable style={[s.btn, { flex: 1 }]} onPress={check} disabled={checking}>
          {checking ? <ActivityIndicator color="#fff" /> : <Text style={s.btnText}>연결 확인</Text>}
        </Pressable>
      </View>

      {!!status && (
        <Text style={{ marginTop: 12, color: status.startsWith('연결 실패') ? C.red : C.text }}>{status}</Text>
      )}
    </ScrollView>
  );
}
