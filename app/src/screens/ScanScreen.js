// 1. 사진 불러오기: 촬영 또는 갤러리(여러 장) → 분석하기
import { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, Alert, Image, Pressable, ScrollView, Text, View } from 'react-native';
import * as ImagePicker from 'expo-image-picker';
import { isFakeMode, scan } from '../api';
import PhotoViewer from '../components/PhotoViewer';
import { C, s } from '../theme';

export default function ScanScreen({ onScanned, focused }) {
  const [photos, setPhotos] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [fake, setFake] = useState(true);
  const [viewing, setViewing] = useState(null); // 크게 보는 사진 번호 (#23)

  useEffect(() => {
    if (focused) isFakeMode().then(setFake);
  }, [focused]);

  const addAssets = (assets) => setPhotos((prev) => [...prev, ...assets]);

  const takePhoto = useCallback(async () => {
    const perm = await ImagePicker.requestCameraPermissionsAsync();
    if (!perm.granted) {
      Alert.alert('카메라 권한이 필요해요', '설정에서 카메라 권한을 허용해 주세요.');
      return;
    }
    const r = await ImagePicker.launchCameraAsync({ mediaTypes: ['images'] });
    if (!r.canceled) addAssets(r.assets);
  }, []);

  const pickPhotos = useCallback(async () => {
    const r = await ImagePicker.launchImageLibraryAsync({
      mediaTypes: ['images'],
      allowsMultipleSelection: true,
      selectionLimit: 10,
    });
    if (!r.canceled) addAssets(r.assets);
  }, []);

  const analyze = async () => {
    if (!photos.length) return;
    setLoading(true);
    setError('');
    try {
      const result = await scan(photos);
      onScanned(result);
      setPhotos([]);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <ScrollView style={s.screen} contentContainerStyle={s.pad}>
      <Text style={s.h1}>사진 불러오기</Text>
      <Text style={[s.sub, { marginBottom: 12 }]}>
        안내문이나 일정표 사진을 찍거나 갤러리에서 여러 장 골라 주세요.
      </Text>

      {fake && (
        <View style={s.banner}>
          <Text style={s.bannerText}>
            가짜 데이터 모드: 사진 내용과 상관없이 예시 결과가 나와요. 설정에서 서버 주소를 넣으면 보드로 보내요.
          </Text>
        </View>
      )}

      <View style={[s.row, { gap: 10 }]}>
        <Pressable style={[s.btn, { flex: 1 }]} onPress={takePhoto}>
          <Text style={s.btnText}>사진 찍기</Text>
        </Pressable>
        <Pressable style={[s.btn, { flex: 1 }]} onPress={pickPhotos}>
          <Text style={s.btnText}>갤러리에서 고르기</Text>
        </Pressable>
      </View>

      {photos.length > 0 && (
        <View style={{ marginTop: 16 }}>
          <Text style={s.label}>고른 사진 {photos.length}장 · 눌러서 크게 보기 · ✕로 빼기</Text>
          <ScrollView horizontal>
            {photos.map((p, i) => (
              // #23: 예전엔 사진을 누르면 바로 빠져서 다시 보려다 지우는 일이 있었다 → 누르면 크게, 빼기는 ✕만
              <Pressable key={p.uri + i} onPress={() => setViewing(i)} style={{ marginRight: 8 }}>
                <Image source={{ uri: p.uri }} style={{ width: 90, height: 120, borderRadius: 8 }} />
                <Pressable
                  onPress={() => setPhotos(photos.filter((_, j) => j !== i))}
                  hitSlop={8}
                  style={{ position: 'absolute', top: 4, right: 4, width: 24, height: 24, borderRadius: 12,
                    backgroundColor: 'rgba(0,0,0,0.6)', alignItems: 'center', justifyContent: 'center' }}
                >
                  <Text style={{ color: '#fff', fontSize: 13, fontWeight: '800' }}>✕</Text>
                </Pressable>
              </Pressable>
            ))}
          </ScrollView>
        </View>
      )}

      <Pressable
        style={[s.btn, { backgroundColor: photos.length ? C.amber : C.line, marginTop: 20 }]}
        onPress={analyze}
        disabled={!photos.length || loading}
      >
        {loading ? (
          <ActivityIndicator color="#fff" />
        ) : (
          <Text style={s.btnText}>{photos.length ? `${photos.length}장 분석하기` : '사진을 먼저 골라 주세요'}</Text>
        )}
      </Pressable>
      {loading && <Text style={[s.sub, { textAlign: 'center', marginTop: 8 }]}>보드에서 글자를 읽는 중...</Text>}
      {!!error && <Text style={s.error}>{error}</Text>}

      <PhotoViewer photos={photos} index={viewing} onClose={() => setViewing(null)} />
    </ScrollView>
  );
}
